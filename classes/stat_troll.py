#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from sqlalchemy import Column, Integer, SmallInteger, String, Date, Index
from sqlalchemy.dialects.postgresql import ARRAY
import modules.globals as sg


# Activité d'un trõll sur un jour, recalculée depuis ses événements (voir modules/stats.py)
class StatTroll(sg.sqlalchemybase):
    __tablename__ = 'stat_troll'
    __table_args__ = (Index('stat_troll_jour', 'jour'),)
    troll_id = Column(Integer, primary_key=True)
    jour = Column(Date, primary_key=True)
    evts = Column(Integer, nullable=False)
    px = Column(Integer, nullable=False)
    # Monstres tués, décès du trõll, PV infligés, subis et soignés
    tues = Column(Integer, nullable=False)
    morts = Column(Integer, nullable=False)
    degats = Column(Integer, nullable=False)
    subis = Column(Integer, nullable=False)
    soins = Column(Integer, nullable=False)
    # Attaques portées et esquivées par la cible, reçues et esquivées par le trõll
    att = Column(Integer, nullable=False)
    att_esq = Column(Integer, nullable=False)
    def_ = Column('def', Integer, nullable=False)
    def_esq = Column(Integer, nullable=False)
    # Sortilèges lancés et résistés par la cible, sortilèges et pouvoirs reçus et résistés par le trõll
    sorts = Column(Integer, nullable=False)
    sorts_resi = Column(Integer, nullable=False)
    pouv = Column(Integer, nullable=False)
    pouv_resi = Column(Integer, nullable=False)
    dla_depassees = Column(Integer, nullable=False)
    # Heure de chaque DLA activée
    heures = Column(ARRAY(SmallInteger))
    # Plus gros coup porté et reçu (PV), et sa description
    max_coup = Column(Integer)
    max_coup_nom = Column(String(250))
    max_recu = Column(Integer)
    max_recu_nom = Column(String(250))


class StatTrollDetail(sg.sqlalchemybase):
    __tablename__ = 'stat_troll_detail'
    __table_args__ = (Index('stat_troll_detail_jour', 'jour'), Index('stat_troll_detail_troll', 'troll_id', 'jour'))
    troll_id = Column(Integer, nullable=False)
    jour = Column(Date, nullable=False)
    # « capa » (compétence ou sortilège), « autre » (autre façon de frapper), « tue » (monstre [âge]), « tueur », « cdm », « mesure » et « gaffe » (classements de coterie)
    genre = Column(String(10), nullable=False)
    nom = Column(String(150), nullable=False)
    n = Column(Integer, nullable=False)
    # Cibles tuées avec cette compétence
    tues = Column(Integer, nullable=False)
    # Plus gros coup (PV) ; pour « tue », PX gagnés
    maxi = Column(Integer)
    # Pas de clé primaire en base : elle doublerait la taille de la table, que seul remplir() écrit, jour par jour
    __mapper_args__ = {'primary_key': [troll_id, jour, genre, nom]}
