#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from classes.being import Being
from classes.being_troll import Troll
from classes.being_troll_private import TrollPrivate
from classes.being_troll_private_capa import TrollPrivateCapa
from classes.guilde import Guilde
from classes.maisonnee import Maisonnee
from classes.being_mob import Mob
from classes.being_mob_meta import MetaMob
from classes.being_mob_private import MobPrivate
from classes.tresor import Tresor
from classes.tresor_meta import MetaTresor
from classes.tresor_private import TresorPrivate
from classes.champi import Champi
from classes.champi_private import ChampiPrivate
from classes.capa_meta import MetaCapa
from classes.lieu import Lieu
from classes.lieu_portail import Portail
from classes.lieu_piege import Piege
from classes.event import Event
from classes.event_aa import aaEvent
from classes.event_cdm import cdmEvent
from classes.event_tp import tpEvent
from classes.event_cp import cpEvent
from classes.event_move import moveEvent
from classes.user import User
from classes.user_mh_call import MhCall
from classes.user_partage import Partage
from classes.coterie import Coterie
from classes.coterie_hook import Hook
from classes.coterie_diplomatie import Diplomatie
from classes.stat_jour import StatJour
from classes.stat_troll import StatTroll, StatTrollDetail
import json
from sqlalchemy import create_engine, orm, text
from sqlalchemy_utils import database_exists, create_database
from sqlalchemy.sql.functions import ReturnTypeFromArgs
from sqlalchemy.orm import object_session
import modules.globals as sg

class unaccent(ReturnTypeFromArgs):
    # ceci ne permet pas d'éviter le warning : Class unaccent will not make use of SQL compilation caching
    #def __init__(self, arg):
    #    self.inherit_cache = False
    #    super().__init__(arg, inherit_cache=False)
    pass

# CLASS DEFINITION
class SqlHelper:

    # Constructor
    def __init__(self, applicationName='scizpy'):
        print('load conf SqlHelper')
        self.load_conf()
        print('connect SqlHelper')
        self.connect(applicationName)
        print('connected SqlHelper')

    # Configuration loader
    def load_conf(self):
        self.db_host = sg.conf[sg.CONF_DB_SECTION][sg.CONF_DB_HOST]
        self.db_port = sg.conf[sg.CONF_DB_SECTION][sg.CONF_DB_PORT]
        self.db_name = sg.conf[sg.CONF_DB_SECTION][sg.CONF_DB_NAME]
        self.db_user = sg.conf[sg.CONF_DB_SECTION][sg.CONF_DB_USER]
        self.db_pass = sg.conf[sg.CONF_DB_SECTION][sg.CONF_DB_PASS]
        self.executemany_mode = sg.conf[sg.CONF_DB_SECTION][sg.CONF_EXECUTEMANY]
        if self.executemany_mode is None:
            self.executemany_mode = 'batch' # sqlalchemy version < 2.0

    # Init the DB (create the tables)
    def init(self):
        sg.sqlalchemybase.metadata.create_all(self.engine)
        with self.engine.begin() as c:
            c.execute(text("CREATE EXTENSION IF NOT EXISTS unaccent"))

    # Connect to the DB (create it if missing)
    def connect(self, applicationName='scizpy'):
        db_url = 'postgresql+psycopg2://%s:%s@%s:%s/%s' % (self.db_user, self.db_pass, self.db_host, self.db_port, self.db_name)
        # La base est en SQL_ASCII : un JSON avec des échappements « \u00e9 » y est refusé ; on envoie le texte tel quel
        self.engine = create_engine(db_url, client_encoding=sg.DEFAULT_CHARSET, pool_size=10, max_overflow=5, executemany_mode=self.executemany_mode, connect_args={"application_name":applicationName},
                                    json_serializer=lambda o: json.dumps(o, ensure_ascii=False))
        if self.db_name is not None and not database_exists(self.engine.url):
            create_database(self.engine.url)
        # Create the session for main querying
        self.sessionMaker = orm.sessionmaker(bind=self.engine, expire_on_commit = False, autoflush=False, autocommit=False)
        self.session = orm.scoped_session(self.sessionMaker)

    # Get a fresh new session
    def new_session(self):
        return orm.scoped_session(self.sessionMaker)

    # Rebind any object to a session (no commit)
    def rebind(self, obj, given_session=None):
        #sg.logger.debug('Rebinding %s...' % obj)
        if given_session is None:
            session = object_session(obj) or self.new_session()
        else:
            session = given_session
        obj = session.merge(obj)
        return session, obj

    # Upsert any object
    def upsert(self, obj, given_session=None, propagate=True):
        #sg.logger.debug('Upserting %s...' % obj)
        if given_session is None:
            #sg.logger.info('avant new session')
            session = self.new_session()
            #sg.logger.info('avant merge')
            obj = session.merge(obj)
            #sg.logger.info('avant commit')
            session.commit()
            session.close()
            if propagate:
                #sg.logger.info('avant reconciliate')
                self.reconciliate(obj)
        else:
            #sg.logger.info('avant given merge')
            obj = given_session.merge(obj)
            if propagate:
                #sg.logger.info('avant given reconciliate')
                self.reconciliate(obj, given_session)
        #sg.logger.info('fin db')
        return obj

    # Upsert any Private
    def reconciliate(self, obj, given_session=None):
        if any(isinstance(obj, c) for c  in [TrollPrivate, MobPrivate, ChampiPrivate, TresorPrivate]):
            #sg.logger.debug('Reconciliating %s...' % obj)
            obj.reconciliate(given_session)
        return obj

    # Delete any object
    def delete(self, obj, given_session=None):
        #sg.logger.debug('Deleting %s...' % obj)
        if given_session is None:
            session = self.new_session()
            obj = session.merge(obj)
            obj = session.delete(obj)
            session.commit()
            session.close()
        else:
            obj = given_session.delete(obj)
        return obj

    # Destructor
    def __del__(self):
        try:
            if self.session is not None:
                self.session.close()
            if self.engine is not None:
                self.engine.dispose()
        except Exception as e:
            pass
