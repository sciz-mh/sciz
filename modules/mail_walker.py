#! /usr/bin/env python3
#coding: utf-8

# IMPORTS
from modules.mail_parser import MailParser
from modules.mail_helper import MailHelper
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

    # Lecture des mails par le groupe sciz. Postfix (virtual) crée les boîtes en 0700 et les mails
    # en 0600 : le walker ouvre au groupe en lecture la boîte et ses dossiers, et chaque mail qu'il range.
    @staticmethod
    def share_with_group(path, mode):
        try:
            st = os.stat(path)
            if (st.st_mode & mode) != mode:
                os.chmod(path, (st.st_mode & 0o7777) | mode)
        except OSError as e:
            sg.logger.warning('Impossible d\'ouvrir \'%s\' au groupe : %s' % (path, e))

    def share_mailbox(self, user):
        box = self.mailDirPath + os.sep + user.mail
        self.share_with_group(box, 0o050)
        try:
            for d in os.scandir(box):
                if d.is_dir(follow_symlinks=False):
                    self.share_with_group(d.path, 0o050)
        except OSError:
            pass

    # Archive routine
    def archive(self, user, file_name, subdir):
        user = user if user is not None else sg.user
        new_file = self.mailDirPath + os.sep + user.mail + os.sep + subdir + os.sep + os.path.basename(file_name)
        try:
            sg.createDirName(new_file)
            self.share_with_group(os.path.dirname(new_file), 0o050)
            os.rename(file_name, new_file)
            self.share_with_group(new_file, 0o040)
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

    # Walker routine
    def walk(self):
        try:
            sg.db.session = sg.db.new_session()
            self.share_mailbox(sg.user)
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
            for file_path, subject, body, froms, headers, time, vie in sorted_mails:
                archiveType = 'error'
                try:
                    objs = self.mp.parse(subject, body, froms, headers, sg.user)
                    if objs == 'UNHANDLED':
                        archiveType = 'unhandled'
                    elif objs is not None:
                        if not type(objs) is list: objs = [objs]
                        with sg.db.sessionMaker() as session:
                            for obj in objs:
                                if isinstance(obj, MailHelper):
                                    continue
                                if obj.owner_id is None or not sg.user.is_same_maisonnee(obj.owner_id):
                                    sg.logger.error("Discarded a forgery for troll '%s', sent to user '%d'" % (obj.owner_id, sg.user.id,))
                                    if archiveType == 'error': archiveType = 'forgery'
                                else:
                                    sg.logger.info('avant db ' + obj.__class__.__name__)
                                    obj = sg.db.upsert(obj, session)
                                    sg.logger.info('apres db')
                                    archiveType = 'archive'
                            if hasattr(self, 'nocommit'):
                                session.rollback()
                                sg.logger.info('apres rollback')
                            else:
                                session.commit()
                                sg.logger.info('apres commit')
                            if archiveType == 'error': archiveType = 'empty'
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
