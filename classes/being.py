#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from sqlalchemy import event, Column, Integer, String
import re
import modules.globals as sg


# Un même monstre change de nom : « Créature Floue » vu de trop loin, « Démon Flou » dans une CdM floue, « Poisson Rouge » le 1er avril
DEGUISEMENT = re.compile(r'\bCréature Floue\b|\bPoisson Rouge\b|\bAbishaii? Rose\b')
FAMILLE_FLOUE = re.compile(r'^(?:[Uu]ne?\s+)?(?:Animal|Démon|Humano[iï]de|Insecte|Monstre|Mort-Vivant) Floue?\b')


def rang_nom(nom):
    """2 : vrai nom ; 1 : sa famille seulement ; 0 : déguisement ; -1 : aucun. Un nom ne remplace jamais un nom de rang supérieur."""
    if not nom:
        return -1
    return 0 if DEGUISEMENT.search(nom) else 1 if FAMILLE_FLOUE.search(nom) else 2


# CLASS DEFINITION
class Being(sg.sqlalchemybase):

    # Constructor is handled by SqlAlchemy, do not override

    # Identifier
    id = Column(Integer, primary_key=True)
    # Name
    nom = Column(String(100))
    # Kind of being
    type = Column(String(50))

    # SQL Table Mapping
    __tablename__ = 'being'
    __mapper_args__ = {
        'polymorphic_identity': 'Créature',
        'polymorphic_on': type,
    }

    @staticmethod
    def is_mob(oid):
        return int(oid) > 300000

    @staticmethod
    def parse_name(oid, nom):
        if oid is None or nom is None:
            return '', '', ''
        if int(oid) > 300000:
            res = re.search(r'(?s)(((?P<mob_det>[Uu]ne?)\s+)?(?P<mob_nom>.+)\s+\[(?P<mob_age>.+)\]\s*(?P<mob_tag>.+)?)', nom)
            if res is not None:
                mob_nom = re.sub(r'\s+', ' ', res.groupdict()['mob_nom']).strip()
                mob_age = re.sub(r'\s+', ' ', res.groupdict()['mob_age']).strip()
                mob_tag = re.sub(r'\s+', ' ', res.groupdict()['mob_tag']).strip() if res.groupdict()['mob_tag'] is not None else ''
                return mob_nom.strip(), mob_age, mob_tag
            nom = re.sub(r'^\s*[Uu]ne?\s+', '', str(nom))   # « une Créature Floue » : pas d'âge dans le mail
        try:
            # str(nom) because we get an integer with nom=100 and re.sub() fails on an integer :(
            # the only professional languages are those with strong typing, including VB.NET :p
            # note that PHP has strong typing for function arguments, return values, class attributes
            return re.sub(r'\s+', ' ', str(nom)).strip(), None, None
        except Exception as e:
            sg.logger.warning("Unrecognized name '%s' for being %s" % (nom, oid))
        return nom, None, None

# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(Being, 'before_insert', propagate=True)
@event.listens_for(Being, 'before_update', propagate=True)
def parse_name(mapper, connection, target):
    nom, age, tag = Being.parse_name(target.id, target.nom)
    if nom is not None: target.nom = nom
    if age is not None: target.age = age
    if tag is not None: target.tag = tag
