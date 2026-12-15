#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from sqlalchemy import Column, Integer, String, Date
import modules.globals as sg


# Compteurs par jour pour les statistiques admin (événements par type, appels MountyHall, appels des intégrations)
class StatJour(sg.sqlalchemybase):
    __tablename__ = 'stat_jour'
    jour = Column(Date, primary_key=True)
    # « evt:<sciz_type> », « mh », « appel:<id du hook> »
    cle = Column(String(80), primary_key=True)
    n = Column(Integer, nullable=False, default=0)
