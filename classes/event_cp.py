#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from classes.event import Event
from classes.lieu import Lieu
from classes.lieu_piege import Piege
from classes.being_mob import Mob
from classes.being_mob_private import MobPrivate
from classes.being_troll_private import TrollPrivate
from sqlalchemy import Column, Integer, String, ForeignKey, event
from sqlalchemy.orm import relationship
import math, re
import modules.globals as sg


# CLASS DEFINITION
class cpEvent(Event):

    # Constructor is handled by SqlAlchemy do not override

    # Unique identifier
    id = Column(Integer, ForeignKey('event.id', ondelete='CASCADE'), primary_key=True)
    # PA dépensés (« Cette action vous a coûté N PA »)
    pa = Column(Integer)
    # Trap identifier
    piege_id = Column(Integer, ForeignKey('lieu_piege.id'), nullable=False)
    # Type (Glue / Feu)
    piege_type = Column(String(50))
    # X axis position
    pos_x = Column(Integer)
    # Y axis position
    pos_y = Column(Integer)
    # N axis position
    pos_n = Column(Integer)
    # MM
    piege_mm = Column(Integer)
    # Number of minimum dices for DEG (D3)
    deg_min = Column(Integer)
    # Number of maximum dices for DEG (D3)
    deg_max = Column(Integer)

    # Associations
    piege = relationship('Piege', primaryjoin='cpEvent.piege_id==Piege.id')

    # SQL Table Mapping
    __tablename__ = 'event_cp'
    __mapper_args__ = {
        'polymorphic_identity': 'Construire un Piège',
        'inherit_condition': id == Event.id
    }

    @property
    def poseur(self):
        """(nom, id) du suivant qui a posé le piège ; None si c'est le trõll"""
        m = re.search(r'(?im)^\s*(?:une?\s+)?([^\n]+?)\s+\((\d+)\)\s+a\s+posé\s+un\s+Piège', self.mail_body or '')
        return (m.group(1), int(m.group(2))) if m else None

    @property
    def poseur_texte(self):
        return '%s (%d)' % self.poseur if self.poseur else None

    # Additional build logics
    def icon(self):
        return 'trap.png'


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(cpEvent, 'before_insert')
def compute_deg(mapper, connection, target):
    if target.owner_id is not None and target.poseur is None:   # les caractéristiques d'un suivant ne sont pas connues
        troll = sg.db.session.get(TrollPrivate, (target.owner_id, target.owner_id))
        if troll.base_esq_min is not None and troll.base_vue_min is not None:
            target.deg_min = math.trunc((troll.base_vue_min + troll.base_esq_min) / 2)
            target.deg_max = math.trunc((troll.base_vue_max + troll.base_esq_max) / 2)


@event.listens_for(cpEvent, 'before_insert')
def upsert_lieu_piege(mapper, connection, target):
    # Get or create the Trap
    piege = sg.db.session.get(Piege, target.piege_id)
    if piege is None:
        piege = Piege(id=target.piege_id, owner_id=target.owner_id, nom='Piège à ' + target.piege_type,
                      type = 'Piège', creation_datetime=target.time, last_seen_at=target.time,
                      last_seen_by=target.owner_id)
        # Update it from the cpEvent event
        sg.copy_properties(target, piege, ['pos_x', 'pos_y', 'pos_n', 'piege_type', 'piege_mm'], False)
        # Upsert it
        sg.db.upsert(piege)


@event.listens_for(cpEvent, 'after_insert')
def upsert_troll_private(mapper, connection, target):
    if target.poseur is None:
        TrollPrivate.seen_at(target, 'CP')
        return
    nom, mob_id = target.poseur
    sg.db.upsert(Mob(id=mob_id, nom=nom))
    mob_private = sg.db.session.get(MobPrivate, (mob_id, target.owner_id)) or MobPrivate(mob_id=mob_id, viewer_id=target.owner_id)
    if sg.stale(mob_private, target.time): return   # mail plus ancien que la fiche
    sg.touch(mob_private, target.time, target.owner_id)
    sg.copy_properties(target, mob_private, ['pos_x', 'pos_y', 'pos_n'], False)
    mob_private.last_seen_at, mob_private.last_seen_by, mob_private.last_seen_with = target.time, target.owner_id, 'CP'
    sg.db.upsert(mob_private)


@event.listens_for(cpEvent, 'before_insert', propagate=True)
def spend_pa(mapper, connection, target):
    if target.poseur is None: TrollPrivate.spend_pa(target.owner_id, 4, target.time)
