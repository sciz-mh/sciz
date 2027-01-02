#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Identity, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
import modules.globals as sg


# CLASS DEFINITION
class Echo(sg.sqlalchemybase):
    """Un écho : une consigne laissée par un admin de la coterie. Général (toute la coterie), ou pour des trõlls et des groupes choisis."""

    # Constructor is handled by SqlAlchemy, do not override

    # Unique identifier
    id = Column(Integer, Identity(always=True), primary_key=True)
    # Coterie identifier
    coterie_id = Column(Integer, ForeignKey('coterie.id', ondelete='CASCADE'), nullable=False, index=True)
    # Dernier admin à l'avoir écrit
    auteur_id = Column(Integer)
    titre = Column(String(60), nullable=False, server_default='Sans titre')
    # HTML nettoyé par modules/echos.py, images comprises (data:)
    texte = Column(Text, nullable=False)
    # Pour toute la coterie
    general = Column(Boolean, nullable=False)
    # Écho pour quelques trõlls : lisible par les autres membres, sans compter dans leurs non lus
    public = Column(Boolean, nullable=False)
    # Destinataires : numéros de trõlls, et de groupes (suivis : un changement du groupe change les destinataires)
    trolls = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    groupes = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    # Priorité : du plus petit au plus grand
    rang = Column(Integer, nullable=False)
    # Fin de validité (heure de Paris) ; ensuite, seuls les admins le voient
    expiration = Column(DateTime)
    # Creation date
    creation_datetime = Column(DateTime, nullable=False, server_default=func.now())

    # SQL Table Mapping
    __tablename__ = 'echo'


class EchoGroupe(sg.sqlalchemybase):
    """Un sous-groupe de trõlls de la coterie, pour leur laisser des échos"""

    id = Column(Integer, Identity(always=True), primary_key=True)
    coterie_id = Column(Integer, ForeignKey('coterie.id', ondelete='CASCADE'), nullable=False, index=True)
    nom = Column(String(40), nullable=False)
    trolls = Column(JSONB, nullable=False)

    # SQL Table Mapping
    __tablename__ = 'echo_groupe'


class EchoLu(sg.sqlalchemybase):
    """Un trõll a lu un écho ; effacé quand son texte change"""

    echo_id = Column(Integer, ForeignKey('echo.id', ondelete='CASCADE'), primary_key=True)
    user_id = Column(Integer, ForeignKey('user.id', ondelete='CASCADE'), primary_key=True)
    lu_datetime = Column(DateTime, nullable=False, server_default=func.now())

    # SQL Table Mapping
    __tablename__ = 'echo_lu'


class Proie(sg.sqlalchemybase):
    """Écho de chasse : un monstre, ou un trõll hors coterie, désigné à un trõll par un admin de la coterie (voir modules/proies.py)"""

    coterie_id = Column(Integer, ForeignKey('coterie.id', ondelete='CASCADE'), primary_key=True)
    troll_id = Column(Integer, ForeignKey('user.id', ondelete='CASCADE'), primary_key=True)
    # Sans lien vers being_mob : le jeu peut montrer un monstre que SCIZ ne connaît pas encore
    mob_id = Column(Integer, primary_key=True, index=True)
    nom = Column(Text, nullable=False)
    auteur_id = Column(Integer)
    # Désigne l'écho de chasse (voir modules/proies.py) : une proie peut être dans plusieurs, pour le même trõll
    creation_datetime = Column(DateTime, primary_key=True, server_default=func.now())
    expiration = Column(DateTime, nullable=False)
    # Groupes choisis (EchoGroupe.id), pour afficher leur nom ; les trõlls visés sont les lignes elles-mêmes
    groupes = Column(JSONB)
    # Priorité de la proie dans son écho, 1 d'abord
    rang = Column(Integer)
    # Couleur de la cible (#rrggbb, une des TEINTES de l'extension) ; vide : le rouge de SCIZ
    couleur = Column(String(7))

    # SQL Table Mapping
    __tablename__ = 'echo_proie'


class CompteDiscord(sg.sqlalchemybase):
    """Compte Discord lié à un trõll par /sciz link ; un compte peut en avoir plusieurs"""

    discord_id = Column(String(20), primary_key=True)
    user_id = Column(Integer, ForeignKey('user.id', ondelete='CASCADE'), primary_key=True, index=True)
    # Nom affiché dans le Profil, pour le reconnaître
    nom = Column(String(100))
    # Quand le mentionner dans les salons : un des PINGS
    ping = Column(String(10), nullable=False, server_default='alertes')

    # Chaque niveau comprend le précédent : ses alertes, ce que d'autres lui font, tous ses événements
    PINGS = ('rien', 'alertes', 'subis', 'tout')

    # SQL Table Mapping
    __tablename__ = 'user_discord'
