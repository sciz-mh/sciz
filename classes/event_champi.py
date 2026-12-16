#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from classes.event import Event
from classes.champi import Champi
from classes.champi_private import ChampiPrivate
from classes.being_troll_private import TrollPrivate
from sqlalchemy import event, inspect, Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.orm.attributes import set_committed_value
import re
import modules.globals as sg


# CLASS DEFINITION
class champiEvent(Event):

    # Constructor is handled by SqlAlchemy do not override

    # Unique identifier
    id = Column(Integer, ForeignKey('event.id', ondelete='CASCADE'), primary_key=True)
    # PA dépensés (« Cette action vous a coûté N PA »)
    pa = Column(Integer)
    # Champi identifier
    champi_id = Column(Integer, ForeignKey('champi.id'), nullable=False)
    # Event type
    type = Column(String(50), nullable=False)
    # Name
    nom = Column(String(50))
    # Quality
    qualite = Column(String(50))
    # X axis position
    pos_x = Column(Integer)
    # Y axis position
    pos_y = Column(Integer)
    # N axis position
    pos_n = Column(Integer)

    # Associations
    champi = relationship('Champi', primaryjoin='champiEvent.champi_id == Champi.id')

    # SQL Table Mapping
    __tablename__ = 'event_champi'
    __mapper_args__ = {
        'polymorphic_identity': 'Champignon',
        'inherit_condition': id == Event.id
    }

    # IDENTIFICATION DE PLUSIEURS CHAMPIGNONS : un mail, un événement par champignon en base, un seul affiché (comme tresorEvent)
    PAR_CIBLE = ('champi_id', 'nom', 'qualite', 'mail_body')

    @property
    def cibles(self):
        """Champignons du mail s'il y en a au moins deux, sinon liste vide"""
        if not (self.type or '').startswith('Identification'):
            return []
        c = {int(m['champi_id']): {'id': int(m['champi_id']), 'nom': m['nom'], 'qualite': m['qualite']}
             for m in re.finditer(sg.regex['champiEvent']['re_idc_ramassage'], self.mail_body or '')}
        return list(c.values()) if len(c) > 1 and self.champi_id is not None and int(self.champi_id) in c else []

    @property
    def doublon(self):
        return bool(self.cibles) and int(self.champi_id) != self.cibles[0]['id']

    @property
    def resume(self):
        if self.doublon or not self.cibles:
            return None
        r = champiEvent(**{c.key: getattr(self, c.key) for c in inspect(champiEvent).column_attrs if c.key not in self.PAR_CIBLE})
        set_committed_value(r, 'owner', self.owner)   # nom du trõll, sans rattacher r à la session
        r.nom = '%d champignons' % len(self.cibles)
        return r

    @property
    def cibles_texte(self):
        return '\n'.join('- %s (%d)' % (' '.join(filter(None, (c['nom'] or 'Champignon Inconnu', c['qualite']))), c['id']) for c in self.cibles)

    # Additional build logics
    def build(self):
        super().build()
        if self.type is not None and 'ramassage' in self.type.lower():
            self.type = 'Cueillette'
        if self.type is not None and 'planter' in self.type.lower():
            self.type = 'Jardinage'
            if hasattr(self, 'flag_planter_nok') and self.flag_planter_nok is not None:
                self.type += ' raté (champignon détruit)'
            else:
                self.type += ' réussi'
        if self.nom is None:
            self.nom = 'Champignon Inconnu'

    def icon(self):
        return 'mushroom-map-icon.svg'


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(champiEvent, 'before_insert')
def upsert_targeted_champi(mapper, connection, target):
    champi = Champi(id=target.champi_id)
    if 'détruit' in (target.type or ''): champi.destroyed = True
    sg.db.upsert(champi)


@event.listens_for(champiEvent, 'after_insert')
def upsert_champi_private(mapper, connection, target):
    # Get or create the ChampiPrivate
    champi_private = sg.db.session.get(ChampiPrivate, (target.champi_id, target.owner_id))
    if champi_private is None: champi_private = ChampiPrivate(champi_id=target.champi_id, viewer_id=target.owner_id)
    elif sg.stale(champi_private, target.time): return   # mail plus ancien que la fiche
    # Update the owner if any
    if target.pos_x is None: champi_private.owner_id = target.owner_id
    # Update it from the champiEvent
    sg.copy_properties(target, champi_private, ['nom', 'qualite'], False)
    sg.copy_properties(target, champi_private, ['pos_x', 'pos_y', 'pos_n'], True)
    sg.touch(champi_private, target.time, target.owner_id)
    if target.type == 'Cueillette':
        champi_private.picker_id = target.owner_id
        champi_private.owner_id = target.owner_id
        champi_private.fraicheur = target.time
    # Upsert it
    sg.db.upsert(champi_private)


@event.listens_for(champiEvent, 'before_insert', propagate=True)
def play(mapper, connection, target):
    if target.doublon: return   # un seul coût par mail
    TrollPrivate.spend_pa(target.owner_id, int(target.pa) if target.pa is not None else 1, target.time)   # coût du mail, sinon 1 PA
