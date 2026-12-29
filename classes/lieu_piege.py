#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from classes.lieu import Lieu
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, text
import modules.globals as sg


# CLASS DEFINITION
class Piege(Lieu):

    # Constructor is handled by SqlAlchemy, do not override

    # Unique identifier
    id = Column(Integer, ForeignKey('lieu.id', ondelete='CASCADE'), primary_key=True)
    # Creation date
    creation_datetime = Column(DateTime)
    # Type (Glue / Feu)
    piege_type = Column(String(50))
    # MM
    piege_mm = Column(Integer)

    # SQL Table Mapping
    __tablename__ = 'lieu_piege'
    __mapper_args__ = {
        'polymorphic_identity': 'Piège',
        'inherit_condition': id == Lieu.id
    }


def retirer_pieges(x, y, n, quand):
    """Piège déclenché sur cette case : il n'existe plus, même s'il était seulement vu (donc sans ligne dans lieu_piege).
    Un piège posé ou revu après ce déclenchement n'est pas concerné."""
    if None in (x, y, n):
        return
    with sg.db.engine.begin() as c:
        c.execute(text("update sciz.lieu set destroyed = true where pos_x = :x and pos_y = :y and pos_n = :n and destroyed is not true "
                       "and (type = 'Piège' or nom like 'Piège%') and (last_seen_at is null or last_seen_at <= :q)"), {'x': x, 'y': y, 'n': n, 'q': quand})
