#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from classes.being_troll import Troll
from classes.tresor import Tresor
from sqlalchemy import event, Column, Integer, String, Text, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
import datetime, re
import modules.globals as sg


# CLASS DEFINITION
class Event(sg.sqlalchemybase):

    # Constructor is handled by SqlAlchemy, do not override

    # Unique identifier
    id = Column(Integer, primary_key=True, autoincrement=True)
    # Owner Troll ID
    owner_id = Column(Integer, ForeignKey('being_troll.id'))
    # Owner Troll name
    owner_nom = Column(String(150))
    # Objets utilisés par l'action (composants d'artisanat : grattage, painthure, mélange…)
    objets = Column(String(500))
    # Datetime
    time = Column(DateTime())
    # Type of event (from MH)
    mh_type = Column(String(50))
    # Type of event (from SCIZ)
    sciz_type = Column(String(50))
    # Mail subject
    mail_subject = Column(String(250))
    # Mail body
    mail_body = Column(Text)
    # RM gain
    rm = Column(Integer)
    # MM gain
    mm = Column(Integer)
    # XP gain
    px = Column(Integer)
    # Tiredness loss
    fatigue = Column(Integer)

    # Associations
    owner = relationship('Troll', primaryjoin='Event.owner_id == Troll.id', viewonly=True)
    #owner_private_troll = relationship('TrollPrivate', primaryjoin='and_(Event.owner_id == TrollPrivate.troll_id, Event.owner_id = TrollPrivate.viewer_id)')

    # SQL Table Mapping
    __tablename__ = 'event'
    # Indexes created by hand in production, declared here for new installs (same names)
    __table_args__ = (
        Index('event_time_idx', 'time'),
        # Volière: latest events of a member (classes/coterie.py, get_events)
        Index('event_owner_time', 'owner_id', 'time', 'id'),
        # Volière filtered by type: latest events of a member for one type
        Index('event_owner_type_time', 'owner_id', 'sciz_type', 'time', 'id'),
    )
    __mapper_args__ = {
        'polymorphic_identity': 'Evénement',
        'polymorphic_on': sciz_type,
    }

    @property
    def pa_texte(self):
        """PA dépensés par l'action : « -2 », « 0 »"""
        pa = getattr(self, 'pa', None)
        return None if pa is None else '-%s' % pa if int(pa) else '0'

    def ligne_seule(self, being_id):
        """Dans l'historique de ce trõll ou monstre : afficher sa ligne à lui plutôt que le texte groupé du mail"""
        return False

    # Additional build logic
    def build(self):
        if type(self.time) is str:
            self.time = datetime.datetime.strptime(self.time, '%d/%m/%Y  %H:%M:%S')
        if getattr(self, 'pa_zero', None) and hasattr(type(self), 'pa'):
            self.pa = 0   # « Cette action ne vous a coûté aucun PA »

    def lire_objets(self, body):
        """« Nom (id) ×n, … » des objets utilisés (remplit self.tresors_detruits), d'après la section objets de sciz_regex.yaml (None si aucun).
        Appelé seulement par les actions d'artisanat : les lignes « - [id] nom » sont trop génériques pour tous les mails."""
        self.tresors_detruits = set()
        if not body:
            return None
        vus = {}
        for cle, rx in (sg.regex.get('objets') or {}).items():
            for m in re.finditer(rx, body):
                nom, tid = re.sub(r'\s+', ' ', m.group('nom')).strip(), m.groupdict().get('id')
                k = '%s (%s)' % (nom, tid) if tid else nom
                vus[k] = vus.get(k, 0) + 1
                if tid and cle.endswith('_detruit'):
                    self.tresors_detruits.add(int(tid))
        return ', '.join(k + (' ×%d' % n if n > 1 else '') for k, n in vus.items())[:500] or None

    def icon(self):
        return 'sciz-logo-quarter.png'


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(Event, 'before_insert', propagate=True)
def upsert_event_owner(mapper, connection, target):
    owner_troll = sg.db.session.get(Troll, target.owner_id)
    if owner_troll is None:
        troll = Troll(id=target.owner_id, nom=target.owner_nom)
        sg.db.upsert(troll)
    elif target.owner_nom is None:
        target.owner_nom = owner_troll.nom


def detruire(tid):
    tresor = sg.db.session.get(Tresor, int(tid)) or Tresor(id=int(tid))
    tresor.destroyed = True
    sg.db.upsert(tresor)


@event.listens_for(Event, 'before_insert', propagate=True)
def mark_tresors_detruits(mapper, connection, target):
    # Potion ou parchemin utilisé, lancé ou reçu (pas les objets réutilisables : Lampe Géniale…)
    for m in re.finditer(r"(?:effet\s+(?:de\s+la\s+Potion|du\s+Parchemin)|réussi\s+à\s+lancer\s+la\s+potion|utilisé\s+un\s+trésor(?=.*?été\s+influencé))\s*:\s*\[(\d+)\]", target.mail_body or '', re.S):
        detruire(m.group(1))
    m = re.search(r"votre\s+Lampe\s+Géniale\s+\((\d+)\)(?=.*?se\s+volatilise)", target.mail_body or '', re.S)
    if m:
        detruire(m.group(1))
    # Trésors consommés par l'action (ingrédients, encre…). Relu depuis mail_body : l'enregistrement par merge
    # crée une nouvelle instance, sans les attributs posés par build(). objets n'est rempli que pour l'artisanat.
    if target.objets is None:
        return
    target.lire_objets(target.mail_body)
    if target.type == 'Concassage' and getattr(target, 'tresor_id', None):
        target.tresors_detruits.add(int(target.tresor_id))   # le trésor concassé (nommé dans le sujet, pas dans le texte)
    for tid in target.tresors_detruits:
        detruire(tid)
