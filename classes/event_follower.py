#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from classes.event import Event
from classes.being_mob import Mob
from classes.being_mob_private import MobPrivate
from sqlalchemy import Column, Integer, String, ForeignKey, event
from sqlalchemy.orm import relationship
import re
import modules.globals as sg


# CLASS DEFINITION
class followerEvent(Event):

    # Constructor is handled by SqlAlchemy do not override

    # Unique identifier
    id = Column(Integer, ForeignKey('event.id', ondelete='CASCADE'), primary_key=True)
    # Follower ID
    follower_id = Column(Integer, ForeignKey('being_mob.id'))
    # Follower name
    follower_nom = Column(String(100))
    # Event type
    type = Column(String(250))
    # Description
    desc = Column(String(150))
    # X axis position
    pos_x = Column(Integer)
    # Y axis position
    pos_y = Column(Integer)
    # N axis position
    pos_n = Column(Integer)

    # Associations
    follower = relationship('Mob', primaryjoin='followerEvent.follower_id == Mob.id')
    owner = relationship('Troll', primaryjoin='followerEvent.owner_id == Troll.id', viewonly=True)

    # SQL Table Mapping
    __tablename__ = 'event_follower'
    __mapper_args__ = {
        'polymorphic_identity': 'Suivant',
        'inherit_condition': id == Event.id
    }

    # Additional build logics
    def build(self):
        super().build()
        self.follower_nom = re.sub(r'^(?:.*?\[MountyHall\]\s*)?(?:[Uu]ne?\s+)?', '', self.follower_nom or '') or None
        if hasattr(self, 'type') and self.type is not None and 'ébroue' in self.type:
            self.type = "Ebrouement"
        else:
            self.type = "Arrivée"

    def build_insulte(self):
        """Un Familier insulte des monstres : le mail ne donne que leurs noms, au milieu d'une phrase qui varie"""
        self.build()
        self.type = 'Insulte'
        phrase = re.search(r'\*{20,}\s*\S+(.*?)\s*\*{20,}', self.mail_body or '', re.S)   # sans le premier mot, « J'àï »
        noms = re.findall(r"[A-ZÉÈÂ][\w'-]*(?:\s+(?:(?:de|du|des|la|le)\s+|d')?[A-ZÉÈÂ][\w'-]*)*", phrase.group(1)) if phrase else []
        self.desc = ' et '.join(noms)[:150] or None

    def icon(self):
        if self.type == 'Insulte':
            return 'profanity.svg'
        return 'follower-map-icon.svg'


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(followerEvent, 'after_insert')
def upsert_mob_private(mapper, connection, target):
    if target.follower_nom: sg.db.upsert(Mob(id=target.follower_id, nom=target.follower_nom))
    # Get or create the MobPrivate
    mob_private = sg.db.session.get(MobPrivate, (target.follower_id, target.owner_id))
    if mob_private is None: mob_private = MobPrivate(mob_id=target.follower_id, viewer_id=target.owner_id)
    elif sg.stale(mob_private, target.time): return   # mail plus ancien que la fiche
    sg.touch(mob_private, target.time, target.owner_id)
    sg.copy_properties(target, mob_private, ['owner_id', 'pos_x', 'pos_y', 'pos_n'], False)
    sg.db.upsert(mob_private)
