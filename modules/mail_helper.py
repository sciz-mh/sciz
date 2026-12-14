#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from subprocess import Popen, PIPE
import modules.globals as sg


# CLASS DEFINITION
class MailHelper:

    # Constructor
    def __init__(self):
        self.load_conf()

    # Configuration loader
    def load_conf(self):
        self.smtp_from = sg.conf[sg.CONF_SMTP_SECTION][sg.CONF_SMTP_FROM]
   
    def build_gmail(self):
        if not hasattr(self, 'sender'):
            sg.logger.warning('Detected GMAIL but failed to parse sender...')
            return
        if not hasattr(self, 'link'):
            sg.logger.warning('Detected GMAIL but failed to parse link...')
            return
        sender = self.sender
        link = self.link
        # Build the answer
        subject = '[SCIZ] Lien de confirmation de transfert GMAIL'
        text = """Voici votre lien de transfert GMAIL pour %s
        ATTENTION, vous recevez 2 messages : l'un pour valider le transfert, l'autre pour l'interdire. Lisez bien ce que dit la page google !
        %s""" % (sg.user.mail, link)
        html = """
        <html>
            <head></head>
            <body>
                <p>Voici votre lien de transfert pour %s</p>
                <p>ATTENTION, vous recevez 2 messages : l'un pour valider le transfert, l'autre pour l'interdire. Lisez bien ce que dit la page google !</p>
                <p>%s</p>
            </body>
        </html>
        """ % (sg.user.mail, link)
        # Send the mail
        self.send_mail(sender, subject, text, html)

    def build_yahoo(self):
        if not hasattr(self, 'link'):
            sg.logger.warning('Detected YAHOO but failed to parse link...')
            return
        link = self.link
        # Build the answer
        subject = '[SCIZ] Lien de confirmation de transfert YAHOO'
        text = 'Votre code de transfert YAHOO pour %s est : %s' % (sg.user.mail, link)
        html = '''
        <html>
            <head></head>
            <body>
                <p>Votre lien de transfert pour %s est : %s</p>
            </body>
        </html>
        ''' % (sg.user.mail, link)
        # Send the mail
        self.send_mail(None, subject, text, html)

    def send_mail(self, to, subject, body_text, body_html):
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = self.smtp_from
        msg['To'] = to if to is not None else sg.user.user_mail
        msg.attach(MIMEText(body_text, 'plain'))
        msg.attach(MIMEText(body_html, 'html'))
        if msg['To'] is not None:

            # sendmail version
            p = Popen(["/usr/sbin/sendmail", "-t", "-oi"], stdin=PIPE)
            p.communicate(msg.as_bytes())
            sg.logger.info(msg.as_string())
        else:
            sg.logger.warning('No address to send back...')


