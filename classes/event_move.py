#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from classes.being_troll_private import TrollPrivate
from classes.event import Event
from sqlalchemy import Column, Integer, String, ForeignKey, event
import modules.globals as sg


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

    def icon(self):
        return 'troll-map-icon.svg'


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(moveEvent, 'after_insert')
def upsert_troll_private(mapper, connection, target):
    """Position (et PA) du trõll, seulement si ce mail est plus récent que la dernière mise à jour
    de son profil par un événement : le mail d'activation de DLA reste la source principale."""
    if target.pos_x is None or target.pos_y is None or target.pos_n is None:
        return
    troll_private = sg.db.session.get(TrollPrivate, (target.owner_id, target.owner_id))
    if troll_private is None:
        troll_private = TrollPrivate(troll_id=target.owner_id, viewer_id=target.owner_id)
    elif troll_private.last_event_update_at is not None and target.time < troll_private.last_event_update_at:
        return
    troll_private.pos_x = target.pos_x
    troll_private.pos_y = target.pos_y
    troll_private.pos_n = target.pos_n
    troll_private.last_seen_at = target.time
    troll_private.last_seen_by = target.owner_id
    troll_private.last_seen_with = target.type
    if target.pa and troll_private.pa is not None:
        troll_private.pa = max(0, troll_private.pa - target.pa)
    troll_private.last_event_update_at = target.time
    troll_private.last_event_update_by = target.owner_id
    sg.db.upsert(troll_private)
