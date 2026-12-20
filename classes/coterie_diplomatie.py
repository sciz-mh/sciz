#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from sqlalchemy import Column, DateTime, ForeignKey, Identity, Integer, String, UniqueConstraint, func
import modules.globals as sg


# CLASS DEFINITION
class Diplomatie(sg.sqlalchemybase):
    """Un trõll, une guilde, un monstre ou une espèce que la coterie surveille. Tous les membres lisent, seuls les admins modifient."""

    # Constructor is handled by SqlAlchemy, do not override

    GENRES = ('troll', 'guilde', 'monstre', 'espece', 'sortes')   # sortes : tous les monstres dont le nom contient l'espèce (Gros Mohrg…)
    STATUTS = ('ennemi', 'surveille', 'ami')   # catégories par défaut, toujours présentes ; une coterie peut en ajouter

    # Unique identifier
    id = Column(Integer, Identity(always=True), primary_key=True)
    # Coterie identifier
    coterie_id = Column(Integer, ForeignKey('coterie.id', ondelete='CASCADE'), nullable=False)
    # Un des GENRES
    genre = Column(String(10), nullable=False)
    # Numéro du trõll, de la guilde ou du monstre ; nom (« Gobelin » ou « Gobelin [Jeune] ») pour une espèce ou ses sortes
    cible = Column(String(150), nullable=False)
    # Clé d'une catégorie de la coterie (un des STATUTS, ou une catégorie ajoutée)
    statut = Column(String(10), nullable=False)
    # Note libre
    note = Column(String(500))
    # Admin qui a écrit la ligne en dernier
    auteur_id = Column(Integer)
    # Creation date
    creation_datetime = Column(DateTime, nullable=False, server_default=func.now())

    # SQL Table Mapping
    __tablename__ = 'coterie_diplomatie'
    __table_args__ = (UniqueConstraint('coterie_id', 'genre', 'cible'), )
