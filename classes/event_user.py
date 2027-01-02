#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from classes.event import Event
from classes.being_troll_private import TrollPrivate
from classes.being_troll import Troll
from sqlalchemy import Column, Integer, String, ForeignKey, event, DateTime
from sqlalchemy.dialects.postgresql import JSONB
import modules.dla_mail as dla_mail
from sqlalchemy.ext.hybrid import hybrid_property
import modules.globals as sg
import datetime, re


RATEE = re.compile(r'Vous\s+avez\s+RAT', re.I)   # compétence ratée


# CLASS DEFINITION
class userEvent(Event):

    # Constructor is handled by SqlAlchemy do not override

    ONE_EVENT_PER_MAIL = ('build_ecriture',)   # le composant étudié est cité plusieurs fois

    # Unique identifier
    id = Column(Integer, ForeignKey('event.id', ondelete='CASCADE'), primary_key=True)
    # Event type
    type = Column(String(250))
    # Description
    desc = Column(String(150))
    # Real life points remaining
    pdv = Column(Integer)
    # Max life points
    pv_max = Column(Integer)
    # Action points remaining
    pa = Column(Integer)
    # Old DLA
    old_dla = Column(DateTime)
    # Next DLA
    next_dla = Column(DateTime)
    # Concentration
    concentration = Column(Integer)
    # X axis position
    pos_x = Column(Integer)
    # Y axis position
    pos_y = Column(Integer)
    # N axis position
    pos_n = Column(Integer)
    # Bonus et Malus en cours et non encore actifs, lus dans le mail d'activation de DLA :
    # {"en_cours": [{"nom", "effets", "tours"}], "a_venir": [...]}
    bms = Column(JSONB)

    @property
    def desc_texte(self):
        return re.sub(r'\(PA (\d+)\)', r'(PA -\1)', self.desc) if self.desc else None

    @hybrid_property
    def str_pdv(self):
        if self.pdv is None:
            return None
        pv_max = self.pv_max if self.pv_max is not None else self.pdv
        return str(self.pdv) + '/' + str(pv_max)

    # SQL Table Mapping
    __tablename__ = 'event_user'
    __mapper_args__ = {
        'polymorphic_identity': 'Utilisateur',
        'inherit_condition': id == Event.id
    }

    # Additional build logics
    def build(self):
        super().build()
        if 'caler' in self.type.lower():
            # « Décaler sa DLA » : seule la nouvelle DLA est donnée
            self.type = 'DLA décalée'
            if getattr(self, 'next_dla', None) is not None:
                self.next_dla = datetime.datetime.strptime(self.next_dla, '%d/%m/%Y %H:%M:%S')
        elif 'entra' in self.type.lower():
            # « S'entraîner » : PX convertis en PI, parfois un niveau et une mouche (détail dans desc)
            self.type = 'Entraînement'
            r = lire(self.mail_body)
            parts = ['PI +%s' % r['pi_gagnes'] if r.get('pi_gagnes') else None, 'PX -%s' % r['px_convertis'] if r.get('px_convertis') else None,
                     'Niveau %s' % r['niveau'] if r.get('niveau') else None, r.get('mouche'),
                     '(PA %s)' % r['pa_cout'] if r.get('pa_cout') else None]
            self.desc = ' '.join(x for x in parts if x)[:150] or None
        elif 'concentrer' in self.type.lower():
            # « Se Concentrer » : 5 % de bonus par PA au prochain jet
            self.type = 'Concentration'
            r = lire(self.mail_body)
            self.desc = '+%s %% (PA %s)' % (r.get('conc_gagnee', '?'), r.get('conc_pa', '?'))
        elif 'relever' in self.type.lower():
            # « Se Relever » : le trõll n'est plus à terre, et a dépensé des PA
            self.type = 'Relevé'
            cout = lire(self.mail_body).get('pa_cout')
            if cout: self.pa = -int(cout)
        elif 'apprendre' in self.type.lower():
            # « Apprendre un Sortilège / une Sonorité / un Maquillage » : le support est détruit
            self.type = 'Apprentissage de ' + self.type.split()[-1].lower()
            r = lire(self.mail_body)
            parts = [r.get('appris'), r.get('appris_niv') and 'niveau ' + r['appris_niv'], r.get('appris_nb') and 'pour %s utilisations à %s%%' % (r['appris_nb'], r['appris_pct']),
                     r.get('appris_bonus') and '+' + r['appris_bonus']]
            self.desc = ' '.join(x for x in parts if x)[:150] or None
            self.pa = -int(r.get('pa_cout', 0)) or None
        elif 'criture' in self.type.lower():
            # « Écriture Magique "Sort" » : étude d'un composant ou d'un champignon
            self.type = 'Écriture Magique' + (' ratée' if RATEE.search(self.mail_body or '') else '')
            r = lire(self.mail_body)
            self.desc = (self.ecrit + (', étude ' + ("d'" if re.match('[AEÉÈIOUY]', r['etudie']) else 'de ') + r['etudie'] if r.get('etudie') else ''))[:150]
            self.pa = -int(r.get('pa_cout', 0)) or None
        elif 'depassée' in self.type.lower():
            self.type = 'DLA dépassée'
        elif 'mortelle' in self.type.lower():
            # « Activation mortelle de votre DLA » : tué en activant (Mortification, venin…), rien d'autre dans le mail
            self.type = 'Activation mortelle'
            self.desc = mort_texte(self.mail_body)
        else:
            if 'report' in self.type.lower():
                self.type = 'DLA reportée'
            if 'activation' in self.type.lower():
                self.type = 'DLA activée'
            if hasattr(self, 'old_dla') and self.old_dla is not None:
                self.old_dla = datetime.datetime.strptime(self.old_dla, '%d/%m/%Y  %H:%M:%S')
            if hasattr(self, 'next_dla') and self.next_dla is not None:
                self.next_dla = datetime.datetime.strptime(self.next_dla, '%d/%m/%Y  %H:%M:%S')
            if hasattr(self, 'fatigue') and self.fatigue is not None:
                if hasattr(self, 'fatigue_bis') and self.fatigue_bis is not None:
                    self.fatigue = int(self.fatigue) + int(self.fatigue_bis)
            else:
                self.fatigue = 0
            if hasattr(self, 'concentration') and self.concentration is not None:
                self.concentration = int(self.concentration) * 5
            # « Vous commencez donc ce tour avec tous vos Points de Vie (223) » : PV au maximum
            if getattr(self, 'pdv', None) is not None and getattr(self, 'pv_max', None) is None:
                self.pv_max = self.pdv
            # Mail d'activation : source principale de l'état du trõll (bonus/malus, tour, états, BM)
            if self.type == 'DLA activée':
                self.dla_mail = dla_mail.parse(getattr(self, 'mail_body', None))
                if self.dla_mail:
                    self.bms = self.dla_mail.get('bms')
                    for k in ('pa', 'pdv', 'pv_max', 'fatigue', 'concentration'):
                        if self.dla_mail.get(k) is not None:
                            setattr(self, k, self.dla_mail[k])

    def icon(self):
        if self.type == 'Activation mortelle':
            return 'tombe.svg'
        if (self.type or '').startswith('DLA'):
            return 'dla.svg'
        return {'Entraînement': 'entrainement.svg', 'Concentration': 'concentration.svg', 'Relevé': 'se-relever.svg', 'Apprentissage de sortilège': 'scroll.svg', 'Apprentissage de sonorité': 'mandolin.svg',
                'Apprentissage de maquillage': 'paintbrush.svg', 'Écriture Magique': 'nib.svg', 'Écriture Magique ratée': 'nib.svg'}.get(self.type, 'troll-map-icon.svg')


def mort_texte(body):
    """« tué par Mortification d'un Mohrg [Ancien] (8081647) » ; les objets perdus ont leur propre mail"""
    par = re.search(r'TUÉ\s+pendant\s+votre\s+activation\s+par\s+(.+?)\s*$', body or '', re.M)
    return (('tué par ' + re.sub(r'\bde (une?) ', r"d'\1 ", par.group(1))) if par else 'tué')[:150]


def lire(body):
    """Valeurs d'un mail de trõll relues dans son texte (entraînement, coût en PA) : l'enregistrement par merge
    perd les attributs posés par build(), le listener relit donc mail_body."""
    r = {}
    for k in ('re_entr_pi', 're_entr_total', 're_entr_niveau', 're_entr_mouche', 're_pa_cout', 're_conc_gagnee', 're_conc_pa',
              're_appris', 're_appris_sort', 're_appris_son', 're_etudie'):
        m = re.search(sg.regex['userEvent'][k], body or '')
        if m: r.update({g: v.strip() for g, v in m.groupdict().items() if v})
    return r


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(userEvent, 'after_insert')
def upsert_troll_private(mapper, connection, target):
    # Get or create the TrollPrivate
    troll_private = sg.db.session.get(TrollPrivate, (target.owner_id, target.owner_id))
    if troll_private is None: troll_private = TrollPrivate(troll_id=target.owner_id, viewer_id=target.owner_id)
    # Update it from the userEvent
    if target.type == 'DLA décalée':
        # Seule la DLA change, et un décalage ne fait que la repousser : un mail en retard
        # (DLA plus ancienne que celle déjà connue, par exemple après une activation) est ignoré
        if target.next_dla is None or (troll_private.next_dla is not None and target.next_dla <= troll_private.next_dla):
            return
        troll_private.next_dla = target.next_dla
        sg.touch(troll_private, target.time, target.owner_id)
        sg.db.upsert(troll_private)
        return
    if target.type == 'Relevé':
        # Un mail plus ancien que la dernière mise à jour de la fiche (une activation par exemple) ne change rien
        if troll_private.last_event_update_at is not None and target.time < troll_private.last_event_update_at:
            return
        troll_private.terre = False
        cout = lire(target.mail_body).get('pa_cout')
        if cout is not None and troll_private.pa is not None:
            troll_private.pa = max(0, troll_private.pa - int(cout))
        sg.touch(troll_private, target.time, target.owner_id)
        sg.db.upsert(troll_private)
        return
    if (target.type or '').startswith(('Apprentissage', 'Écriture')):
        TrollPrivate.spend_pa(target.owner_id, -int(target.pa or 0), target.time)
        return
    if target.type == 'Concentration':
        if troll_private.is_stale(target.time):
            return
        r = lire(target.mail_body)
        troll_private.base_concentration = (troll_private.base_concentration or 0) + int(r.get('conc_gagnee', 0))
        if troll_private.pa is not None: troll_private.pa = max(0, troll_private.pa - int(r.get('conc_pa', 0)))
        sg.touch(troll_private, target.time, target.owner_id)
        sg.db.upsert(troll_private)
        return
    if target.type == 'Entraînement':
        if troll_private.is_stale(target.time):
            return
        r = lire(target.mail_body)
        if r.get('pi_dispo') is not None: troll_private.pi_disp = int(r['pi_dispo'])
        if r.get('pi_gagnes') is not None and troll_private.pi is not None: troll_private.pi += int(r['pi_gagnes'])
        if r.get('pa_cout') is not None and troll_private.pa is not None: troll_private.pa = max(0, troll_private.pa - int(r['pa_cout']))
        troll = sg.db.session.get(Troll, target.owner_id) if r.get('niveau') or r.get('mouche') else None
        if troll is not None:
            if r.get('niveau'): troll.niv = int(r['niveau'])
            if r.get('mouche') and troll.nb_mouche is not None: troll.nb_mouche += 1
            sg.db.upsert(troll)
        sg.touch(troll_private, target.time, target.owner_id)
        sg.db.upsert(troll_private)
        return
    # Activation ou dépassement de DLA plus ancien que la fiche (mail retraité) : rien ne change
    if troll_private.is_stale(target.time):
        return
    if target.type == 'Activation mortelle':
        # Mort : le reste de la fiche attend la prochaine activation
        troll_private.pdv = 0
        sg.touch(troll_private, target.time, target.owner_id)
        sg.db.upsert(troll_private)
        return
    if target.type == 'DLA dépassée':
        # Le nouveau tour n'est pas encore activé : seule la DLA passée est connue, le reste de la fiche est gardé
        troll_private.next_dla = target.time
        sg.touch(troll_private, target.time, target.owner_id)
        sg.db.upsert(troll_private)
        return
    troll_private.pa = target.pa
    troll_private.fatigue = target.fatigue
    troll_private.pos_x = target.pos_x
    troll_private.pos_y = target.pos_y
    troll_private.pos_n = target.pos_n
    if target.pos_x is not None:
        troll_private.last_seen_at, troll_private.last_seen_by, troll_private.last_seen_with = target.time, target.owner_id, 'DLA'
    # FIXME: several DLA of concentration
    troll_private.base_concentration = target.concentration
    troll_private.pdv = target.pdv
    troll_private.next_dla = target.next_dla
    troll_private.nb_att_sub = 0
    # Le reste de l'état vient du mail d'activation (bonus/malus, total de PV, tour, états)
    etat = dla_mail.parse(target.mail_body) if target.type == 'DLA activée' else None   # relu : dla_mail ne survit pas au merge
    if etat:
        dla_mail.apply(troll_private, etat)
    sg.touch(troll_private, target.time, target.owner_id)
    # Upsert it
    sg.db.upsert(troll_private)


if __name__ == '__main__':
    b = "Trõll n°1 : XVous avez été TUÉ pendant votre activation par Venin Virulent de une Reine Mante [Larve] (8103296)\nVous avez laissé tomber un trésor et Une centaine de GG'.\n"
    assert mort_texte(b) == "tué par Venin Virulent d'une Reine Mante [Larve] (8103296)", mort_texte(b)
    assert mort_texte('') == 'tué'
    print('OK')
