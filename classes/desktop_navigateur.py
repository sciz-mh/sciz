#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from sqlalchemy import Column, DateTime, ForeignKey, Identity, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY
import modules.globals as sg


# CLASS DEFINITION
class Navigateur(sg.sqlalchemybase):
    """Un navigateur où un joueur reçoit les notifications desktop. Plusieurs trõlls d'une maisonnée peuvent partager le même."""

    # Constructor is handled by SqlAlchemy, do not override

    # Unique identifier
    id = Column(Integer, Identity(always=True), primary_key=True)
    # User identifier
    user_id = Column(Integer, ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    # Adresse et clés données par le navigateur : lui seul sait lire ce qui y est envoyé
    endpoint = Column(String(1000), nullable=False)
    p256dh = Column(String(100), nullable=False)
    auth = Column(String(50), nullable=False)
    # Coteries dont il veut les notifications
    coteries = Column(ARRAY(Integer), nullable=False)
    # Celles dont il ne veut que les alertes (modules/alertes.py)
    alertes = Column(ARRAY(Integer), nullable=False, server_default='{}')
    # Creation date
    creation_datetime = Column(DateTime, nullable=False, server_default=func.now())

    # SQL Table Mapping
    __tablename__ = 'desktop_navigateur'
    __table_args__ = (UniqueConstraint('user_id', 'endpoint'), )
