#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from classes.coterie_hook import Hook
from web.server import webapp as application
from modules.admin_helper import AdminHelper
from modules.requester import Requester
from modules.sql_helper import SqlHelper
from modules.notifier import Notifier
from modules.mh_caller import MhCaller
from classes.user import User
from classes.lieu_portail import Portail
from classes.lieu_piege import Piege
from classes.coterie import Coterie
from logging.handlers import RotatingFileHandler
from modules.mail_parser import MailParser
from modules.mail_helper import MailHelper
import email, mailbox, datetime
import sys, os, argparse, codecs, logging, traceback, yaml, re
import modules.globals as sg
from sqlalchemy import sql


# CLASS DEFINITION
class SCIZ:

    # Constructor
    def __init__(self, conf_file, logging_level):
        if (hasattr(sg, 'initDone')):
            sg.logger = logging.getLogger('sciz')
            return

        # Load the default conf
        with codecs.open(conf_file, 'r', sg.DEFAULT_CHARSET) as fp:
            sg.conf = yaml.safe_load(fp)

        # Load the regexs
        regex_file = os.path.dirname(conf_file) + os.sep + sg.conf[sg.CONF_INSTANCE_SECTION][sg.CONF_INSTANCE_REGEX_FILE]
        with codecs.open(regex_file, 'r', sg.DEFAULT_CHARSET) as fp:
            sg.regex = yaml.safe_load(fp)

        # Load the default format
        format_file = os.path.dirname(conf_file) + os.sep + sg.conf[sg.CONF_INSTANCE_SECTION][sg.CONF_INSTANCE_FORMAT_FILE]
        with codecs.open(format_file, 'r', sg.DEFAULT_CHARSET) as fp:
            sg.format = yaml.safe_load(fp)

        # Load the formulas
        format_file = os.path.dirname(conf_file) + os.sep + sg.conf[sg.CONF_INSTANCE_SECTION][sg.CONF_INSTANCE_FORMULA_FILE]
        with codecs.open(format_file, 'r', sg.DEFAULT_CHARSET) as fp:
            sg.formulas = yaml.safe_load(fp)

        # Set up the loggers and store them globally
        logger_file = sg.conf[sg.CONF_LOG_SECTION][sg.CONF_LOG_FILE]
        logger_file_max_size = sg.conf[sg.CONF_LOG_SECTION][sg.CONF_LOG_FILE_MAX_SIZE]
        logger_formatter = sg.conf[sg.CONF_LOG_SECTION][sg.CONF_LOG_FORMATTER]
        formatter = logging.Formatter(logger_formatter)
        sg.createDirName(logger_file)
        files = [('sciz', logger_file)]
        res = re.search(r'(.+)\.log', logger_file)
        if res is not None:
            for logger_name in ['walker', 'updater', 'server', 'cleaner', 'test']:
                files.append((logger_name, res.group(1) + '_' + logger_name + '.log'))
        for logger_name, file in files:
            try:
                log_file = RotatingFileHandler(file, 'a', logger_file_max_size, 1)
            except Exception as e:
                print('init class SCIZ erreur rotating ' + file)
            log_file.setLevel(logging_level)
            log_file.setFormatter(formatter)
            logger = logging.getLogger(logger_name)
            logger.setLevel(logging_level)
            logger.addHandler(log_file)
            print('init class SCIZ add ' + file + ' a logger ' + logger_name)
        sg.logger = logging.getLogger('sciz')
        # Set up the database connection and store it globally
        try:
            sg.db = SqlHelper('sciz' + sys.argv[1])
        except Exception as e:
            sg.db = SqlHelper('scizweb')

        # Set up the admin helper and store it globally
        print('init Admin')
        sg.ah = AdminHelper()

        # Set up the requester and store it globally
        print('init Requester')
        sg.req = Requester()

        # Set up the notifier and store it globally
        print('init Notifier')
        sg.no = Notifier()

        # Set up the mh caller and store it globally
        print('init MhCaller')
        sg.mc = MhCaller()
        
        sg.initDone = True

    # Test
    def test(self):
        print('test des mails dans /home/rouletabille/exemples/mails')
        sg.logger = logging.getLogger('test')
        sg.wk.mailDirPath = '/home/rouletabille/exemples/mails'
        sg.wk.mp.debug = True;
        sg.user = sg.db.session.get(User, 80117)
        sg.wk.walk()
        sg.user = sg.db.session.get(User, 91305)
        sg.wk.walk()

        print('end of test')
        pass


# MAIN
if __name__ == '__main__':

    print('process args')
    # Command line arguments handling
    parser = argparse.ArgumentParser(
            description='Système de Chauve-souris Interdimensionnel pour Zhumains',
            epilog='From Põm³ with love')

    parser.add_argument('-c', '--conf',
            metavar='CONFIG_FILE', type=str, default='confs/sciz_main.yaml',
            help='specify the .yaml configuration file')

    parser.add_argument('-l', '--logging-level',
            metavar='LOGGING_LEVEL', default='INFO', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
            help='specify the level of logging')

    group = parser.add_mutually_exclusive_group()
    group.add_argument('-i', '--init',
            action='store_true',
            help='instruct SCIZ to setup the things like database structure and painting')

    group.add_argument('-w', '--walker',
            nargs='?', const=True, default=None,
            metavar='USER_ID',
            help='instruct SCIZ to start the mail walker, auto-magical-indefinitely or once for a specified user')

    group.add_argument('-u', '--updater',
            nargs='?', const=True, default=None,
            metavar='USER_ID',
            help='instruct SCIZ to start the MH updater, auto-magical-indefinitely or once for a specified user')

    group.add_argument('-s', '--server',
            nargs='?', const=True, default=None,
            help='instruct SCIZ to start the web server')

    group.add_argument('-v', '--vacuum',
            nargs='?', const=True, default=None,
            help='instruct SCIZ to start the vacuum cleaner')

    group.add_argument('-t', '--test',
            action='store_true',
            help='do a test you wrote')

    parser.add_argument('rargs', nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    args = parser.parse_args()
    #sg.logger.info('apres args')

    # SCIZ startup
    sg.sciz = None
    try:
        sg.sciz = SCIZ(args.conf, args.logging_level)
        sg.logger.info('The bats woke up!')
        if any(arg not in [None, False, True] for arg in [args.walker, args.updater]):
            sg.user = sg.db.session.get(User, args.walker or args.updater)
            if sg.user is None:
                sg.logger.error('The specified user %s does not exist...' % (args.walker or args.updater))
                sys.exit(1)
        if args.init is not None and args.init:
            sg.logger.info('Initializing...')
            sg.ah.init()
        elif args.walker is not None:
            sg.logger.info('Starting the walker...')
            print('Creating the walker')
            sg.logger = logging.getLogger('walker')
            print('Starting the walker')
            sg.ah.walk()
        elif args.updater is not None:
            sg.logger.info('Starting the updater...')
            sg.logger = logging.getLogger('updater')
            sg.ah.update(args.rargs)
        elif args.server is not None:
            sg.logger.info('Starting the web server from sciz.py...')
            sg.logger = logging.getLogger('server')
            web_port = sg.conf[sg.CONF_WEB_SECTION][sg.CONF_WEB_PORT]
            web_domain = sg.conf[sg.CONF_WEB_SECTION][sg.CONF_WEB_DOMAIN]
            application.run(host=web_domain, port=web_port)
        elif args.vacuum is not None:
            sg.logger.info('Starting the vacuum cleaner...')
            sg.logger = logging.getLogger('cleaner')
            sg.ah.vacuum()
        elif args.test is not None:
            sg.logger.info('Testing SCIZ...')
            sg.sciz.test()
        else:
            parser.print_help()
    except Exception as e:
        print('The bats went sick. Check the log file?', file=sys.stderr)
        if sg.logger is not None:
            sg.logger.exception(e)
        traceback.print_exc()
        sys.exit(1)
    sg.logger.info('Nothing else to do. Bats went to sleep.')
