#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from classes.being_troll_private import TrollPrivate
from classes.event import Event
from classes.lieu import Lieu
from classes.lieu_portail import Portail
from sqlalchemy import Column, Integer, ForeignKey, event, select
from sqlalchemy.orm import relationship
import modules.globals as sg


# CLASS DEFINITION
class tpEvent(Event):

    # Constructor is handled by SqlAlchemy do not override

    # Unique identifier
    id = Column(Integer, ForeignKey('event.id', ondelete='CASCADE'), primary_key=True)
    # PA dépensés (« Cette action vous a coûté N PA »)
    pa = Column(Integer)
    # Portal identifier
    portail_id = Column(Integer, ForeignKey('lieu_portail.id'), nullable=False)
    # X axis position
    pos_x = Column(Integer)
    # Y axis position
    pos_y = Column(Integer)
    # N axis position
    pos_n = Column(Integer)
    # X axis destination
    pos_x_dst = Column(Integer)
    # Y axis destination
    pos_y_dst = Column(Integer)
    # N axis destination
    pos_n_dst = Column(Integer)
    # X axis dispersion
    pos_x_disp = Column(Integer)
    # Y axis dispersion
    pos_y_disp = Column(Integer)
    # N axis dispersion
    pos_n_disp = Column(Integer)

    # Associations
    portail = relationship('Portail', primaryjoin='tpEvent.portail_id==Portail.id')

    # SQL Table Mapping
    __tablename__ = 'event_tp'
    __mapper_args__ = {
        'polymorphic_identity': 'Téléportation',
        'inherit_condition': id == Event.id
    }

    # Additional build logics
    def icon(self):
        return 'portal.png'

# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(tpEvent, 'before_insert')
def upsert_lieu_portail(mapper, connection, target):
    # Get or create the Portail
    portail = sg.db.session.get(Portail, target.portail_id)
    if portail is None:
        portail = Portail(id=target.portail_id, owner_id=target.owner_id, nom='Portail de Téléportation',
                          type='Portail', creation_datetime=target.time,
                          last_seen_at=target.time, last_seen_by=target.owner_id)
        # Update it from the tpEvent event
        sg.copy_properties(target, portail,
                           ['pos_x', 'pos_y', 'pos_n', 'pos_x_dst', 'pos_y_dst', 'pos_n_dst', 'pos_x_disp',
                            'pos_y_disp', 'pos_n_disp'],
                           False)
        if connection.execute(select(Lieu.id).where(Lieu.id == target.portail_id)).first():
            # Déjà vu dans une vue, donc connu comme simple lieu : il ne manque que sa partie portail
            connection.execute(Portail.__table__.insert().values({c.name: getattr(portail, c.name) for c in Portail.__table__.columns}))
            connection.execute(Lieu.__table__.update().where(Lieu.__table__.c.id == target.portail_id).values(owner_id=target.owner_id))
        else:
            # Upsert it
            sg.db.upsert(portail)


@event.listens_for(tpEvent, 'after_insert')
def upsert_troll_private(mapper, connection, target):
    TrollPrivate.seen_at(target, 'TP')


@event.listens_for(tpEvent, 'before_insert', propagate=True)
def play(mapper, connection, target):
    t = sg.db.session.get(TrollPrivate, (target.owner_id, target.owner_id))
    t.pa = 0
    sg.db.upsert(t)
