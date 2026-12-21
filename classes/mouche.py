#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
import modules.globals as sg


# Mouches d'un trõll, rapportées par le script statique SP_Mouche
class Mouche(sg.sqlalchemybase):
    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey('being_troll.id', ondelete='CASCADE'), index=True)
    nom = Column(String(100))
    type = Column(String(50))
    age = Column(Integer)          # en jours
    presence = Column(String(10))  # LA : présente
    vu_at = Column(DateTime)

    __tablename__ = 'mouche'
