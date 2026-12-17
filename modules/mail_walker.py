#! /usr/bin/env python3
#coding: utf-8

# IMPORTS
from modules.mail_parser import MailParser
from modules.mail_helper import MailHelper
from classes.event import Event
from classes.user import User
from modules import desktop
from operator import itemgetter
import email, mailbox, os, datetime, re
import modules.globals as sg


# CLASS DEFINITION
class MailWalker:

    # Constructor
    def __init__(self):
        self.mp = MailParser()
        self.load_conf()

    # Configuration loader
    def load_conf(self):
        self.mailDirPath = sg.conf[sg.CONF_MAIL_SECTION][sg.CONF_MAIL_PATH]
        self.mailMaxRetention = sg.conf[sg.CONF_INSTANCE_SECTION][sg.CONF_INSTANCE_MAIL_RETENTION]
        self.re_time = re.compile(sg.regex[sg.CONF_SECTION_COMMON][sg.CONF_NOTIF_TIME])
        self.re_vie = re.compile(sg.regex[sg.CONF_SECTION_BATTLE][sg.CONF_NOTIF_VIE])

    # Archive routine
    def archive(self, user, file_name, subdir):
        user = user if user is not None else sg.user
        new_file = self.mailDirPath + os.sep + user.mail + os.sep + subdir + os.sep + os.path.basename(file_name)
        try:
            sg.createDirName(new_file)
            os.rename(file_name, new_file)
        except (OSError, IOError) as e:
            sg.logger.error('Fail to move mail \'%s\' to \'%s\'! Error: %s' % (file_name, new_file, e))

    # Purge routine
    def purge(self, user, subdir):
        user = user if user is not None else sg.user
        dir_path = self.mailDirPath + os.sep + user.mail + os.sep + subdir + os.sep
        ago = datetime.datetime.now() - datetime.timedelta(minutes=self.mailMaxRetention)
        try:
            n = 0
            for f in os.listdir(dir_path):
                last_modified_date = datetime.datetime.fromtimestamp(os.path.getmtime(dir_path + os.sep + f))
                if last_modified_date < ago:
                    os.remove(dir_path + os.sep + f)
                    n += 1
        except (OSError, IOError) as e:
            # sg.logger.warning('Fail to purge \'%s\' mail directory! Error: %s' % (dir_path, e))
            pass
        if (n > 0):
            sg.logger.info('deleted %d mail(s) dans %s pour %s (%d)', n, subdir, user.nom, user.id)

    # Heure MH d'un mail, pour le tri : une heure illisible ne doit pas bloquer toute la boîte du joueur
    @staticmethod
    def mh_time(match):
        if match:
            try:
                return datetime.datetime.strptime(match.groupdict()['time'], '%d/%m/%Y %H:%M:%S')
            except ValueError:
                sg.logger.warning('Heure illisible dans un mail : %s' % match.groupdict()['time'][:60])
        return datetime.datetime.now()

    # Mail d'un trõll que SCIZ ne connaît pas dans cette maisonnée : MountyHall tranche, et le trõll est alors inscrit
    @staticmethod
    def rattacher(troll_id):
        if int(troll_id) not in sg.mc.maisonnee_officielle(sg.user.id):
            return False
        sg.logger.info('Trõll %s rattaché à la maisonnée de %d (liste MH)' % (troll_id, sg.user.id))
        User.rattacher([sg.user.id, int(troll_id)])
        return True

    # Walker routine
    def walk(self):
        try:
            # Session neuve à chaque boîte, et la précédente fermée : sinon sa connexion reste ouverte (« idle in
            # transaction ») et, boîte après boîte, le pool de connexions s'épuise (mails en erreur « QueuePool limit »)
            old, sg.db.session = sg.db.session, sg.db.sessionMaker()
            old.close()
            # Rattache l'utilisateur à la nouvelle session (chargé dans l'ancienne, il serait détaché)
            sg.user = sg.db.session.merge(sg.user)
            # Open the mailbox
            mbox = mailbox.Maildir(self.mailDirPath + os.sep + sg.user.mail, create=True)
            # Build a sorted list of key-message by 'Date' header #RFC822
            sorted_mbox = sorted(mbox.iteritems(), key=lambda x: email.utils.parsedate(x[1].get('Date')))
            # Then get the actuals mails
            #actual_mails = [(mbox.get_file(item[0])._file.name, email.message_from_string(mbox.get_string(item[0]))) for item in sorted_mbox]
            actual_mails = []
            for item in sorted_mbox:
                try:
                    s = mbox.get_string(item[0])
                    m = (mbox.get_file(item[0])._file.name, email.message_from_string(s))
                    actual_mails.append(m)
                except Exception as e:
                    sg.logger.error('exception au parsing \'%s\'' % mbox.get_file(item[0])._file.name, exc_info=True)
                    sg.logger.exception(e)
                    self.archive(sg.user, mbox.get_file(item[0])._file.name, 'exception')

            parsed_mails = [(file_path, self.mp.parse_mail(mail)) for (file_path, mail) in actual_mails]
            # Then re-sort by MH date, then by remaining life points (multiple events at same time)
            parsed_mails_with_attrs = [(n, s, b, f, h, self.re_time.search(b) if b else None, self.re_vie.search(b) if b else None) for (n, (s, b, f, h)) in parsed_mails]
            parsed_mails_with_attrs = [(n, s, b, f, h, self.mh_time(t), int(v.groupdict()['vie']) if v else 0) for (n, s, b, f, h, t, v) in parsed_mails_with_attrs]
            sorted_mails = sorted(parsed_mails_with_attrs, key=itemgetter(5, 6))
            sg.logger.info('%s mails parsed for user %s !' % (len(sorted_mails), sg.user.mail,))
            # Finally walk over the mails
            recus = []   # événements enregistrés, pour les notifications desktop
            for file_path, subject, body, froms, headers, time, vie in sorted_mails:
                archiveType = 'error'
                try:
                    objs = self.mp.parse(subject, body, froms, headers, sg.user)
                    if objs == 'UNHANDLED':
                        archiveType = 'unhandled'
                    elif objs is not None:
                        if not type(objs) is list: objs = [objs]
                        saved, crees = False, []
                        with sg.db.sessionMaker() as session:
                            # Même mail reçu dans deux boîtes de la maisonnée : la seconde copie est archivée sans rien créer
                            ev = next((o for o in objs if isinstance(o, Event)), None)
                            if ev is not None and session.query(Event.id).filter(Event.owner_id == ev.owner_id, Event.time == ev.time, Event.mail_body == ev.mail_body).first():
                                sg.logger.info('Copie d\'un mail déjà enregistré, ignorée')
                                objs, saved = [], True
                            for obj in objs:
                                if isinstance(obj, MailHelper):
                                    continue
                                if obj.owner_id is None or not (sg.user.is_same_maisonnee(obj.owner_id) or self.rattacher(obj.owner_id)):
                                    sg.logger.error("Discarded a forgery for troll '%s', sent to user '%d'" % (obj.owner_id, sg.user.id,))
                                    if archiveType == 'error': archiveType = 'forgery'
                                else:
                                    sg.logger.info('avant db ' + obj.__class__.__name__)
                                    obj = sg.db.upsert(obj, session)
                                    sg.logger.info('apres db')
                                    saved = True
                                    if isinstance(obj, Event):
                                        crees.append(obj)
                            if hasattr(self, 'nocommit'):
                                session.rollback()
                                sg.logger.info('apres rollback')
                            else:
                                session.commit()
                                sg.logger.info('apres commit')
                            # « archive » seulement après le commit : un échec d'enregistrement doit finir dans error/
                            # (archive/ est purgé selon la date d'origine du mail, donc aussitôt)
                            if saved: archiveType = 'archive'
                            elif archiveType == 'error': archiveType = 'empty'
                            if not hasattr(self, 'nocommit'):
                                recus += [o.id for o in crees]
                    else:
                        archiveType = 'unrecognized'
                # If anything goes wrong parsing a mail, it will land here (hopefully)
                except Exception as e:
                    sg.logger.error('Failed to handle mail \'%s\'' % file_path, exc_info=True)
                    sg.logger.exception(e)
                finally:
                    self.archive(sg.user, file_path, archiveType)
            # Push reverse hook for the whole maisonnee
            # (in case the user is using the mail of another linked user)
            if sg.db.session is not None:
                sg.db.session.close()
            sg.db.session, sg.user = sg.db.rebind(sg.user)
            desktop.envoyer(recus)
            users = [sg.user]
            if sg.user.troll.maisonnee is not None:
                users = [t.user for t in sg.user.troll.maisonnee.trolls]
            if hasattr(sg.wk.mp, 'debug'):
                print('nb user=%d' % len(users))
            for u in users:
                for p in u.partages_actifs + [u.partage_perso]:
                    if p.coterie is not None and p.coterie.hook_miaou is not None:
                        if hasattr(sg.wk.mp, 'debug'):
                            print('send event to miaou')
                        p.coterie.hook_miaou.trigger(False)
        except (OSError, IOError, mailbox.Error) as e:
            sg.logger.error('Fail to scan mail directory! Error: %s' % e)
        finally:
            if sg.db.session is not None:
                sg.db.session.close()
