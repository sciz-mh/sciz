#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from classes.being import Being, rang_nom
from sqlalchemy import event, func, inspect, literal, Column, Integer, String, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.ext.hybrid import hybrid_property
from classes.being_mob_meta import MetaMob
import modules.globals as sg


# CLASS DEFINITION
class Mob(Being):

    # Constructor is handled by SqlAlchemy, do not override

    # Unique identifier
    id = Column(Integer, ForeignKey('being.id', ondelete='CASCADE'), primary_key=True)
    # Metamob ID
    metamob_id = Column(Integer, ForeignKey('being_mob_meta.id', ondelete='SET NULL'))
    # Tattoo
    tag = Column(String(50))
    # Age
    age = Column(String(50))
    # Race
    race = Column(String(50))
    # Dead ?
    mort = Column(Boolean, default=False)

    # Assosiations
    mob_meta = relationship('MetaMob', back_populates='mobs', primaryjoin='Mob.metamob_id == MetaMob.id')
    mob_privates = relationship('MobPrivate', back_populates='mob', primaryjoin='Mob.id == MobPrivate.mob_id')

    # SQL Table Mapping
    __tablename__ = 'being_mob'
    __mapper_args__ = {
        'polymorphic_identity': 'Monstre',
        'inherit_condition': id == Being.id
    }

    @hybrid_property
    def nom_complet(self):
        return ' '.join(filter(None, (self.nom, self.age and '[%s]' % self.age, self.tag, '(%d)' % self.id)))

    @hybrid_property
    def blason_uri(self):
        if self.mob_meta is not None:
            return self.mob_meta.blason_uri
        return None

    @hybrid_property
    def link(self):
        return sg.conf[sg.CONF_MH_SECTION][sg.CONF_LINK_MOB] + str(self.id)

    @staticmethod
    def link_metamob(mob, rebind=False):
        # Espèce du bestiaire au nom le plus long contenu dans le nom du monstre, cherchée par la base
        if not mob.nom:
            return mob
        metamob = sg.db.session.query(MetaMob).filter(func.strpos(literal(mob.nom), MetaMob.nom) > 0) \
            .order_by(func.length(MetaMob.nom).desc(), MetaMob.id).first()
        if metamob is None:
            return mob
        mob.metamob_id = metamob.id
        if rebind:
            mob.mob_meta = metamob
        # Get the race if we have a similar mob
        similar_mob = sg.db.session.query(Mob).filter(Mob.metamob_id == mob.metamob_id).first()
        if similar_mob is not None:
            mob.race = similar_mob.race
        return mob

# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(Mob, 'before_update')
def garde_vrai_nom(mapper, connection, target):
    avant = inspect(target).attrs.nom.history.deleted
    if avant and rang_nom(target.nom) < rang_nom(avant[0]):
        for attr in ('nom', 'age', 'tag'):   # l'âge et le surnom vont avec le nom
            ancien = inspect(target).attrs[attr].history.deleted
            if ancien: setattr(target, attr, ancien[0])

@event.listens_for(Mob, 'before_insert')
@event.listens_for(Mob, 'before_update')
def link_metamob(mapper, connection, target):
    if target.metamob_id is None:
        Mob.link_metamob(target)

