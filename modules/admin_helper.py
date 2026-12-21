#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from modules.mail_walker import MailWalker
from modules.mh_caller import MhCaller
from modules import stats, mh_statiques
from classes.user import User
from classes.user_mh_call import MhCall
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer
from sqlalchemy import sql
import datetime, os, time, re, threading
import modules.globals as sg


# CLASS DEFINITION 
class AdminHelper:

    # Constructor
    def __init__(self):
        self.load_conf()
        sg.wk = MailWalker()
        sg.mc = MhCaller()

    # Configuration loader
    def load_conf(self):
        self.mailDirPath = sg.conf[sg.CONF_MAIL_SECTION][sg.CONF_MAIL_PATH]
        self.ftpRefresh = sg.conf[sg.CONF_INSTANCE_SECTION][sg.CONF_INSTANCE_FTP_REFRESH]
        self.mailRetention = sg.conf[sg.CONF_INSTANCE_SECTION][sg.CONF_INSTANCE_MAIL_RETENTION]

    # Initializer, create the SQL schema
    def init(self):
        sg.db.init()

    # Mail walker
    def walk(self):
        # One time call
        if sg.user is not None:
            sg.logger.info('Walking the mails of user %s...' % sg.user.id)
            sg.wk.walk()
            return
        # Watchdog setup (les handlers sont appelés un par un par le thread de l'Observer)
        # Watchdog definition
        class MailFileHandler(FileSystemEventHandler):

            def __init__(self, mailDirPath):
                super()
                self.mailDirPath = mailDirPath
                # Le parcours périodique (fil principal) et l'observateur partagent sg.user et la session
                self.lock = threading.Lock()

            def on_created(self, event):
                if not event.is_directory and os.sep + 'new' + os.sep in event.src_path:
                    self.process(event.src_path)

            def on_moved(self, event):
                if not event.is_directory and os.sep + 'new' + os.sep in event.dest_path:
                    self.process(event.dest_path)

            def on_modified(self, event):
                self.on_created(event)

            def on_deleted(self, event):
                pass

            def process(self, path):
                with self.lock:
                    self._process(path)

            def _process(self, path):
                if os.path.exists(path): # Mail could have been processed while waiting
                    try:
                        m = re.search(r"%s(%s)?(?P<user_id>[^\.%s]+)" % (self.mailDirPath, os.sep, os.sep), path)
                        user_id = m.group('user_id')
                        sg.logger.info('New mails for user %s !' % (user_id,))
                        sg.user = sg.db.session.get(User, user_id)
                        if sg.user is not None:
                            sg.wk.walk()
                            sg.logger.info('Done mails for user %s !' % (user_id,))
                        else:
                            sg.logger.error("Mail received for %s, but user does not exist inside the databse..." % (user_id,))
                    except Exception as e:
                        sg.db.session.rollback()
                        sg.logger.exception(e)
        # L'observateur ne voit que les mails qui arrivent : au démarrage puis toutes les 10 minutes, on traite
        # aussi les boîtes qui ont du courrier en attente (redémarrage, événement manqué).
        mfh, obs = MailFileHandler(self.mailDirPath), Observer()
        def pending_boxes():
            for box in sorted(os.listdir(self.mailDirPath)):
                new_dir = os.path.join(self.mailDirPath, box, 'new')
                pending = os.listdir(new_dir) if os.path.isdir(new_dir) else []
                if pending:
                    mfh.process(os.path.join(new_dir, pending[0]))
        # Watchdog start
        obs.schedule(mfh, self.mailDirPath, recursive=True)
        print('Start file observer')
        obs.start()
        print('File observer started')
        sg.logger.info('File observer started')
        try:
            while True:
                pending_boxes()
                time.sleep(600)
        except KeyboardInterrupt:
            obs.stop()
        obs.join()

    # MH Updater
    def update(self, scripts=None):
        # One time call for a SP
        if sg.user is not None:
            sg.logger.info('Calling MH for user %s...' % sg.user.id)
            sg.mc.call(sg.user, scripts)
            return
        # Infinite refresh of FTP and SP
        last_ftp_call = None
        while True:
            now = datetime.datetime.now()
            if sg.time_in_between(now.time(), datetime.time(4), datetime.time(5)):
                time.sleep(60)
                continue
            if last_ftp_call is None or (now - last_ftp_call).total_seconds() >= self.ftpRefresh * 60:
                try:
                    sg.mc.guildes_ftp_call()
                    sg.mc.trolls2_ftp_call()
                    sg.mc.monstres_ftp_call()
                    sg.mc.tresors_ftp_call()
                    sg.mc.capas_ftp_call()
                    sg.mc.stations_ftp_call()
                    sg.mc.events_ftp_call()
                    last_ftp_call = now
                except Exception as e:
                    sg.logger.warning('Error while calling MH FTP : %s' % e)
                    sg.logger.exception(e)
                    sg.db.session.rollback()
            users = sg.db.session.query(User).filter(User.mh_api_key != '').all()
            for user in users:
                try:
                    if user.should_refresh_dynamic_sp:
                        last_call = user.mh_calls.filter(MhCall.status == 0, MhCall.type == 'Dynamique').order_by(MhCall.time.desc()).first()
                        if last_call is None or last_call.nom == 'Vue2':
                            called = sg.mc.profil4_sp_call(user)
                        else:
                            called = sg.mc.vue2_sp_call(user)
                        # This routine is heavy load, we keep it cool for a little while
                        if called:
                            time.sleep(1)
                    # Scripts statiques : un par tour de boucle et par trõll, dans sa limite (trõll actif, mot de passe bon)
                    if (user.max_mh_sp_static or 0) > 0 and user.max_mh_sp_dynamic > 0 and user.mh_sp_avant_desactivation is None \
                            and mh_statiques.compte(user.id) < min(user.max_mh_sp_static, mh_statiques.MAX_STA_SOI):
                        dus = mh_statiques.dus(user)
                        if dus and mh_statiques.appelle(user, dus[0]):
                            time.sleep(1)
                except Exception as e:
                    sg.logger.warning('Error while calling MH SP for user %s : %s' % (user.id, e))
                    sg.logger.exception(e)
                    sg.db.session.rollback()
            # Ferme la transaction ouverte par les requêtes du tour (sinon « idle in transaction »)
            sg.db.session.commit()
            time.sleep(60)

    # Vacuum cleaner
    def vacuum(self):
        # Mail directory purge
        last_mail_purge = None
        last_vacuum = None
        while True:
            now = datetime.datetime.now()
            if now.hour == 4 and (last_mail_purge is None or last_mail_purge.date() != now.date()):   # une fois par nuit
                users = sg.db.session.query(User).all()
                for user in users:
                    sg.wk.purge(user, 'archive')
                last_mail_purge = now
                try:
                    sg.logger.info('%d appels MountyHall anciens effacés' % stats.purge_mh_calls(sg.db.session))
                    stats.remplir(sg.db.session)
                except Exception as e:
                    sg.logger.exception(e)
                    sg.db.session.rollback()
            if (last_vacuum is None or (now - last_vacuum).total_seconds() >= 36000) and now.hour == 9:
                sg.db.session.execute(sql.text("delete from event_cp where piege_id in (select id from lieu_piege lp where lp.creation_datetime < (now() - interval '12' month))"))
                sg.db.session.execute(sql.text("delete from lieu where id in (select id from lieu_piege lp where lp.creation_datetime < (now() - interval '12' month))"))
                sg.db.session.commit()
                msg = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S") + ' fin des suppressions pièges'
                sg.logger.info(msg)
                print(msg)
                last_vacuum = datetime.datetime.now()
            # Ferme la transaction ouverte par les requêtes du tour (sinon « idle in transaction » qui bloque les ALTER)
            sg.db.session.commit()
            time.sleep(60)
