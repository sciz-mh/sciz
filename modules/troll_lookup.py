#!/usr/bin/env python3
#coding: utf-8
#
# Trõlls connus d'une coterie : recherche (auto-complétion) et fiche.
# Remplace la requête « %troll » de l'ancien Requester.
#
# Ce qu'une coterie voit d'un trõll vient des lignes TrollPrivate de ses membres actifs :
# - la ligne d'un membre sur lui-même (son profil) si ce membre partage « Mon profil » ;
# - ce qu'un membre sait des autres trõlls (AA, combats, vue) s'il partage ses événements ou sa vue.

# IMPORTS
from classes.being_troll import Troll
from classes.being_troll_private import TrollPrivate
from modules.sql_helper import unaccent
from sqlalchemy import and_, or_, cast, String
import datetime, re
import modules.globals as sg


def coterie_viewers(coterie):
    """(membres qui partagent leur profil, membres qui partagent leurs événements ou leur vue)"""
    profile, seen = set(), set()
    for p in coterie.partages_actifs or []:
        if p.sharingProfile:
            profile.add(p.user_id)
        if p.sharingEvents or p.sharingView:
            seen.add(p.user_id)
    return profile, seen


def visible_filter(coterie):
    profile, seen = coterie_viewers(coterie)
    own = and_(TrollPrivate.troll_id == TrollPrivate.viewer_id, TrollPrivate.viewer_id.in_(profile))
    others = and_(TrollPrivate.troll_id != TrollPrivate.viewer_id, TrollPrivate.viewer_id.in_(seen))
    return or_(own, others)


def search_trolls(coterie, text, limit=25):
    """Trõlls connus de la coterie dont le nom contient chaque mot tapé, ou dont le numéro
    commence par les chiffres tapés. Renvoie [(id, nom, race, niv)], ceux dont le nom
    commence par le premier mot d'abord."""
    text = (text or '').strip()
    query = sg.db.session.query(Troll.id, Troll.nom, Troll.race, Troll.niv) \
        .join(TrollPrivate, TrollPrivate.troll_id == Troll.id) \
        .filter(visible_filter(coterie))
    if text.isdigit():
        query = query.filter(cast(Troll.id, String).like(text + '%'))
        first = None
    else:
        words = [w for w in (sg.flatten(p) for p in re.split(r'\W+', text)) if w]
        if not words:
            return []
        for w in words:
            query = query.filter(unaccent(Troll.nom).ilike('%' + w + '%'))
        first = words[0]
    rows = query.distinct().limit(200).all()
    rows.sort(key=lambda r: (first is not None and not sg.flatten(r[1] or '').startswith(first), (r[1] or '').lower(), r[0]))
    return rows[:limit]


def _freshness(row):
    dates = [d for d in (row.last_event_update_at, row.last_sp4_update_at, row.last_seen_at) if d is not None]
    return max(dates) if dates else datetime.datetime.min


def troll_fiche(coterie, troll_id):
    """Fiche texte d'un trõll telle que la coterie la connaît, et le trõll lui-même.
    Le profil du trõll (sa propre ligne) passe avant ce que les autres en savent ;
    à défaut, l'information la plus récente. (None, None) si la coterie ne le connaît pas."""
    rows = sg.db.session.query(TrollPrivate) \
        .filter(TrollPrivate.troll_id == troll_id, visible_filter(coterie)).all()
    if not rows:
        return None, None
    own = [r for r in rows if r.viewer_id == r.troll_id]
    row = own[0] if own else max(rows, key=_freshness)
    return sg.no.stringify(row), row.troll
