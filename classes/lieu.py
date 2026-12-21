#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from sqlalchemy import Column, Integer, Boolean, String, DateTime, Float, ForeignKey, Index, event, and_, select
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import relationship
import modules.globals as sg


# CLASS DEFINITION
class Lieu(sg.sqlalchemybase):

    # Constructor is handled by SqlAlchemy, do not override

    # Unique identifier
    id = Column(Integer, primary_key=True)
    # User ID (for privacy of special places like traps)
    owner_id = Column(Integer, ForeignKey('being_troll.id', ondelete='SET NULL'))
    # Name
    nom = Column(String(250))
    # Type of place (from SCIZ)
    type = Column(String(50))
    # X axis position
    pos_x = Column(Integer)
    # Y axis position
    pos_y = Column(Integer)
    # N axis position
    pos_n = Column(Integer)
    # Destroyed ?
    destroyed = Column(Boolean, default=False)
    # Last seen at ?
    last_seen_at = Column(DateTime)
    # Last seen by ?
    last_seen_by = Column(Integer, ForeignKey('being_troll.id', ondelete='SET NULL'))
    # Last seen with ?
    last_seen_with = Column(String(50))
    # Gare de T.G.V. ? Avec son prix et son facteur de distance, d'après la liste publique de MountyHall relue chaque nuit
    tgv = Column(Boolean)
    tgv_prix = Column(Integer)
    tgv_facteur = Column(Float)
    # Tanières rapportées par les scripts statiques : guilde d'une grande tanière, dernier relevé du contenu et qui l'a fait
    guilde_id = Column(Integer)
    stock_vu_at = Column(DateTime)
    stock_par = Column(Integer)

    # Associations
    owner = relationship('Troll', back_populates='owned_lieux', primaryjoin='Lieu.owner_id == Troll.id')

    # SQL Table Mapping
    __tablename__ = 'lieu'
    __table_args__ = (Index('lieu_tgv', 'id', postgresql_where=tgv),)
    __mapper_args__ = {
        'polymorphic_identity': 'Lieu',
        'polymorphic_on': type,
    }

    @hybrid_property
    def tooltip(self):
        return '%s (%s)' % (self.nom, self.id)

    def enregistrer(self, connection):
        # Déjà vu dans une vue, donc connu comme simple lieu : il ne manque que sa partie propre (portail, piège)
        if connection.execute(select(Lieu.id).where(Lieu.id == self.id)).first():
            table = type(self).__table__
            connection.execute(table.insert().values({c.name: getattr(self, c.name) for c in table.columns}))
            connection.execute(Lieu.__table__.update().where(Lieu.__table__.c.id == self.id).values(owner_id=self.owner_id))
        else:
            sg.db.upsert(self)


@event.listens_for(Lieu, 'after_insert')
@event.listens_for(Lieu, 'after_update')
def mark_old_place_destroyed(mapper, connection, target):
    # Un seul lieu par case : le nouveau remplace les plus anciens (pas l'inverse, ni quand on marque un lieu détruit)
    if target.destroyed or target.pos_x is None:
        return
    quand = lambda l: getattr(l, 'creation_datetime', None) or l.last_seen_at
    places_already_at_pos = [p for p in sg.db.session.query(Lieu).filter(and_(Lieu.id != target.id,
                                                                       Lieu.destroyed.isnot(True),
                                                                       Lieu.pos_x == target.pos_x,
                                                                       Lieu.pos_y == target.pos_y,
                                                                       Lieu.pos_n == target.pos_n)).all()
                             if quand(target) is None or quand(p) is None or quand(p) <= quand(target)]
    session = sg.db.new_session()
    for place in places_already_at_pos:
        place.destroyed = True
        sg.db.upsert(place, session)
    session.commit()
    session.close()

