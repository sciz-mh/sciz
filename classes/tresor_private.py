#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from classes.tresor_meta import MetaTresor
from sqlalchemy import event, or_, Column, Integer, String, Boolean, DateTime, ForeignKey, Index, PrimaryKeyConstraint
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import relationship
import modules.globals as sg
import datetime


EFFET_MAX = 1000   # octets : la base compte les octets, pas les lettres (« é » en prend deux)


# CLASS DEFINITION
class TresorPrivate(sg.sqlalchemybase):

    # Constructor is handled by SqlAlchemy, do not override

    # Public Tresor ID
    tresor_id = Column(Integer, ForeignKey('tresor.id', ondelete='CASCADE'))
    # Trol who has a view on the privates of this tresor
    viewer_id = Column(Integer, ForeignKey('being_troll.id', ondelete='CASCADE'))
    # Troll with ownership of the tresor
    owner_id = Column(Integer, ForeignKey('being_troll.id', ondelete='SET NULL'))
    # Metatresor ID
    metatresor_id = Column(Integer, ForeignKey('tresor_meta.id', ondelete='SET NULL'))
    # Type
    nom = Column(String(250))
    # Templates
    templates = Column(String(250))
    # Quality (ore)
    # qualite = Column(String(50))
    # Material
    # materiau = Column(String(50))
    # Solidity
    # solidite = Column(String(50))
    # Weight (min)
    poids = Column(String(50))
    # State
    etat = Column(String(50))
    # Mithril ?
    mithril = Column(Boolean, default=False)
    # Effect
    effet = Column(String(EFFET_MAX))
    # X axis position
    pos_x = Column(Integer)
    # Y axis position
    pos_y = Column(Integer)
    # N axis position
    pos_n = Column(Integer)
    # Last seen at ?
    last_seen_at = Column(DateTime)
    # Last seen by ?
    last_seen_by = Column(Integer, ForeignKey('being_troll.id', ondelete='SET NULL'))
    # Last seen with ?
    last_seen_with = Column(String(50))
    # Last Event update at ?
    last_event_update_at = Column(DateTime)
    # Last Event update by ?
    last_event_update_by = Column(Integer, ForeignKey('being_troll.id', ondelete='SET NULL'))
    # Last event update ID ?
    last_event_update_id = Column(Integer, ForeignKey('event.id', ondelete='SET NULL'))
    # Last Reconciliation at ?
    last_reconciliation_at = Column(DateTime)
    # Last Reconciliation by ?
    last_reconciliation_by = Column(Integer, ForeignKey('being_troll.id', ondelete='SET NULL'))
    # Stocks rapportés par les scripts statiques (modules/mh_statiques.py) : où est l'objet
    emplacement = Column(String(20))       # equipement, taniere, grande_taniere, gowap ; vide : plus vu dans un stock
    contenant_id = Column(Integer)         # le trõll, la tanière ou le gowap
    equipe = Column(Integer)               # emplacement d'équipement donné par MountyHall (0 : pas porté)
    prix = Column(Integer)                 # en tanière
    reserve_pour = Column(Integer)         # en tanière : trõll à qui l'objet est réservé
    identifie = Column(Boolean)
    stock_vu_at = Column(DateTime)

    # Associations
    tresor_meta = relationship('MetaTresor', back_populates='tresor_privates', primaryjoin='TresorPrivate.metatresor_id == MetaTresor.id')
    tresor = relationship('Tresor', back_populates='tresor_privates', primaryjoin='TresorPrivate.tresor_id == Tresor.id')
    viewer = relationship('Troll', back_populates='viewed_tresor_privates', primaryjoin='TresorPrivate.viewer_id == Troll.id', viewonly=True)
    owner = relationship('Troll', back_populates='owned_tresor_privates', primaryjoin='TresorPrivate.owner_id == Troll.id and TresorPrivate.viewer_id == Troll.id')

    # SQL Table Mapping
    __tablename__ = 'tresor_private'
    # Index : dernières positions vues par un membre (modules/carte.py)
    __table_args__ = (PrimaryKeyConstraint('tresor_id', 'viewer_id'), Index('tresor_private_viewer_seen_idx', 'viewer_id', 'last_seen_at'))

    @hybrid_property
    def tooltip(self):
        return '%s (%s)' % (self.tresor.type, self.tresor_id)

    @hybrid_property
    def type(self):
        if self.tresor_meta is not None:
            return self.tresor_meta.type
        return None

    @hybrid_property
    def nom_complet(self):
        return '%s (%d)' % (self.nom, self.tresor_id)

    @staticmethod
    def appris():
        """Fiches remplies par leur propre trõll (ses mails, son inventaire), pas par une ancienne copie venue peut-être d'une autre coterie"""
        return or_(TresorPrivate.last_event_update_at.isnot(None), TresorPrivate.stock_vu_at.isnot(None), TresorPrivate.emplacement.isnot(None))

    # Ni le nom ni l'effet ne sont recopiés : la fiche d'un membre irait sinon dans ses autres coteries. On les lit chez celui qui les a appris (appris)
    def reconciliate(self, given_session=None):
        from classes.user import User
        user = sg.db.session.get(User, self.viewer_id)
        if user is not None:
            now = datetime.datetime.now()
            recents = sg.plus_recents(self, 'tresor_id', given_session or sg.db.session)
            for my_partage in user.partages_actifs:
                # Sharing view
                if my_partage.sharingView:
                    for partage in my_partage.coterie.partages_actifs:
                        tresor_private = TresorPrivate(tresor_id=self.tresor_id, viewer_id=partage.user_id,
                                                       last_reconciliation_at=now,
                                                       last_reconciliation_by=self.viewer_id)
                        sg.copie_partagee(self, tresor_private, ['pos_x', 'pos_y', 'pos_n'], recents)
                        sg.db.upsert(tresor_private, given_session, False)
                # Sharing Event
                if my_partage.sharingEvents:
                    for partage in my_partage.coterie.partages_actifs:
                        tresor_private = TresorPrivate(tresor_id=self.tresor_id, viewer_id=partage.user_id,
                                                       last_reconciliation_at=now,
                                                       last_reconciliation_by=self.viewer_id)
                        sg.copie_partagee(self, tresor_private, ['owner_id', 'pos_x', 'pos_y', 'pos_n', 'last_seen_at'], recents)
                        sg.db.upsert(tresor_private, given_session, False)


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(TresorPrivate, 'before_insert')
@event.listens_for(TresorPrivate, 'before_update')
def link_metatresor(mapper, connection, target):
    if target.metatresor_id is None:
        target.metatresor_id, target.nom, target.templates, _ = MetaTresor.link_metatresor(target)
