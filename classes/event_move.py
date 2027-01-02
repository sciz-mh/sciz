#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from classes.being_troll_private import TrollPrivate
from classes.event import COURSE_RATEE, COURSE_REUSSIE, Event, PIEGE, camouflage_perdu, evenements, mouches_perdues, piege_texte, subir_evenements
from classes.lieu_piege import retirer_pieges
from sqlalchemy import Column, Integer, String, ForeignKey, event
import modules.globals as sg
import re


# CLASS DEFINITION
class moveEvent(Event):
    """Simple déplacement du trõll : Déplacement Éclair, saut de portail, TGV.
    Met à jour la position du trõll (et ses PA) si le mail est plus récent que son profil."""

    # Constructor is handled by SqlAlchemy do not override

    # Unique identifier
    id = Column(Integer, ForeignKey('event.id', ondelete='CASCADE'), primary_key=True)
    # Kind of move ('Déplacement Éclair', 'Saut de portail', 'TGV')
    type = Column(String(50))
    # Arrival
    pos_x = Column(Integer)
    pos_y = Column(Integer)
    pos_n = Column(Integer)
    # Departure, when the mail gives it (portal position)
    src_x = Column(Integer)
    src_y = Column(Integer)
    src_n = Column(Integer)
    # Portal taken
    portail_id = Column(Integer)
    # PA spent
    pa = Column(Integer)
    # Side effect (portal disorientation) and its duration
    capa_effet = Column(String(250))
    capa_tour = Column(Integer)

    # SQL Table Mapping
    __tablename__ = 'event_move'
    __mapper_args__ = {
        'polymorphic_identity': 'Déplacement',
        'inherit_condition': id == Event.id
    }

    # Additional build logics
    def build(self):
        super().build()
        if getattr(self, 'type', None) is not None:
            t = self.type.lower()
            self.type = 'Déplacement Éclair' if 'clair' in t else 'Portail démoniaque' if 'moniaque' in t else 'Saut de portail' if 'portail' in t else 'TGV' if 'tgv' in t else self.type
        if getattr(self, 'pa_zero', None) is not None:
            self.pa = 0
        for attr in ('pos_x', 'pos_y', 'pos_n', 'src_x', 'src_y', 'src_n', 'portail_id', 'pa', 'capa_tour'):
            v = getattr(self, attr, None)
            if v is not None:
                setattr(self, attr, int(v))
        if getattr(self, 'capa_effet', None) is not None:
            self.capa_effet = self.capa_effet.strip().rstrip('.')[:250]

    @property
    def en_tete_caracs(self):
        """Événement aléatoire ou piège pendant le déplacement : « Chute : N -1 PV -41 », « Piège à Feu : PV -30 RM +1 », « MOUCHES -6 » (lac)"""
        return ' ; '.join([texte for _, _, _, texte in evenements(self.mail_body)] + list(filter(None, [piege_texte(self.mail_body), mouches_perdues(self.mail_body)]))) or None

    @property
    def effet_texte(self):
        """« camouflage perdu, désorienté : … » ; coupé au point, car les anciens mails enregistrés gardent la phrase qui suit"""
        effet = (self.capa_effet or '').split('.')[0]
        return ', '.join(filter(None, [camouflage_perdu(self.mail_body), 'désorienté : ' + effet if effet else None])) or None

    @property
    def vers_texte(self):
        if self.pos_x is None:
            return None
        return 'dans le lac' if re.search(r'pataugé\s+dans\s+un\s+lac', self.mail_body or '', re.I) else 'vers'

    @property
    def type_texte(self):
        """« Déplacement Éclair (course réussie) » : lu dans le mail, car un DE à 0 PA peut aussi venir d'un point de triche"""
        body = self.mail_body or ''
        course = ' (course réussie)' if COURSE_REUSSIE.search(body) else ' (course ratée)' if COURSE_RATEE.search(body) else ''
        return self.type + course if self.type else self.type

    def icon(self):
        return 'deplacement-eclair.svg' if self.type == 'Déplacement Éclair' else 'saut-de-portail.svg' if 'ortail' in (self.type or '') else 'deplacement.svg'


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(moveEvent, 'after_insert')
def retirer_piege_declenche(mapper, connection, target):
    # Le piège était sur la case d'arrivée
    if PIEGE.search(target.mail_body or ''):
        retirer_pieges(target.pos_x, target.pos_y, target.pos_n, target.time)


@event.listens_for(moveEvent, 'after_insert')
def upsert_troll_private(mapper, connection, target):
    """Position (et PA) du trõll, seulement si ce mail est plus récent que la dernière mise à jour
    de son profil par un événement : le mail d'activation de DLA reste la source principale."""
    if target.pos_x is None or target.pos_y is None or target.pos_n is None:
        return
    troll_private = sg.db.session.get(TrollPrivate, (target.owner_id, target.owner_id))
    if troll_private is None:
        troll_private = TrollPrivate(troll_id=target.owner_id, viewer_id=target.owner_id)
    elif sg.stale(troll_private, target.time):
        return
    troll_private.pos_x = target.pos_x
    troll_private.pos_y = target.pos_y
    troll_private.pos_n = target.pos_n
    troll_private.last_seen_at = target.time
    troll_private.last_seen_by = target.owner_id
    troll_private.last_seen_with = target.type
    if target.pa and troll_private.pa is not None:
        troll_private.pa = max(0, troll_private.pa - target.pa)
    subir_evenements(troll_private, target.mail_body, position=False)
    sg.touch(troll_private, target.time, target.owner_id)
    sg.db.upsert(troll_private)
