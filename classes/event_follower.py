#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from classes.event import Event
from classes.being_mob import Mob
from classes.being_mob_private import MobPrivate
from classes.being_troll_private import TrollPrivate
from classes.event_tresor import tresorEvent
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

    # ÉBROUEMENT : le suivant dépose ses trésors au sol ; la liste est dans le mail
    LISTE_MAX = 50   # un mail a listé 239 trésors, trop pour un message Discord

    @property
    def tresors(self):
        """Trésors déposés, chacun avec le même texte que dans une identification"""
        return [re.sub(r'^[^:]*:\s*', '', sg.no.stringify(tresorEvent(tresor_id=int(i), nom=re.sub(r'\s*\(Inconnu\)$', '', nom), effet=effet)))
                for i, nom, effet in re.findall(r"(?m)^\s*-\s*\[(\d+)\]\s*(.+?)(?:\s+((?:ATT|ESQ|DEG|REG|VUE|PV|PVMAX|TOUR|Armure|RM|MM|Concentration|Fatigue|Camouflage|Effet\s+\S+|Durée|Nombre\s+d'utilisation)\s*:.*?|[^\s|]+\s*\|.*?))?\s*$", self.mail_body or '')
                ] if self.type == 'Ebrouement' and self.voliere else []

    @property
    def desc_texte(self):
        t = self.tresors
        return self.desc if not t else t[0] if len(t) == 1 else '%d trésors' % len(t)

    @property
    def resume(self):
        return self if len(self.tresors) > 1 else None   # sa ligne habituelle, puis la liste

    @property
    def cibles_texte(self):
        t = self.tresors
        return '\n'.join(['- ' + x for x in t[:self.LISTE_MAX]] + (['- et %d autres' % (len(t) - self.LISTE_MAX)] if len(t) > self.LISTE_MAX else []))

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

    def build_golemologie(self):
        """Golem construit (sans numéro dans le mail), réparé ou reprogrammé"""
        self.build()
        fait = re.sub(r'\s+', ' ', getattr(self, 'golem', None) or '')
        self.type = 'Golemologie' if fait else 'Golemologie ratée'
        self.follower_nom = (self.follower_nom or 'Golem').encode()[:100].decode('utf-8', 'ignore')
        self.desc = ' '.join(filter(None, (
            'construit' if fait == 'construire' else 'nouveaux ordres' if fait.startswith('tripat') else fait.replace('réparer', 'réparé') or None,
            '(PA -%d)' % cout_pa(self.mail_body) if cout_pa(self.mail_body) else None)))[:150] or None

    def icon(self):
        if self.type == 'Insulte':
            return 'profanity.svg'
        return 'follower-map-icon.svg'


def cout_pa(body):
    m = re.search(sg.regex['userEvent']['re_pa_cout'], body or '')
    return int(m['pa_cout']) if m else 0


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(followerEvent, 'after_insert')
def upsert_mob_private(mapper, connection, target):
    if (target.type or '').startswith('Golemologie'):
        TrollPrivate.spend_pa(target.owner_id, cout_pa(target.mail_body), target.time)
    if target.follower_id is None: return   # golem construit ou raté : le mail ne donne pas son numéro
    if target.follower_nom: sg.db.upsert(Mob(id=target.follower_id, nom=target.follower_nom))
    # Get or create the MobPrivate
    mob_private = sg.db.session.get(MobPrivate, (target.follower_id, target.owner_id))
    if mob_private is None: mob_private = MobPrivate(mob_id=target.follower_id, viewer_id=target.owner_id)
    elif sg.stale(mob_private, target.time): return   # mail plus ancien que la fiche
    sg.touch(mob_private, target.time, target.owner_id)
    sg.copy_properties(target, mob_private, ['owner_id', 'pos_x', 'pos_y', 'pos_n'], False)
    sg.db.upsert(mob_private)
