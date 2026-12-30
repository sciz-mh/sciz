#!/usr/bin/env python3
#coding: utf-8
#
# Monstres connus d'une coterie : derniers rencontrés, recherche (auto-complétion) et fiche ;
# trõlls et monstres des derniers événements (/sciz event).
# Comme pour les trõlls (troll_lookup), on lit les lignes des membres qui partagent :
# - caractéristiques (CdM), blessure, capacité, aggro : membres qui partagent leurs événements ;
# - position : membres qui partagent leur vue ou leurs événements, vue par un membre de la coterie.

# IMPORTS
from classes.being import rang_nom
from classes.being_mob import Mob
from classes.being_mob_private import MobPrivate, aggro_retenue
from classes.event_cdm import FOURCHETTES as RANGES, cdms_du_monstre, recoupe
from modules.troll_lookup import coterie_sharers
from sqlalchemy import text as sql_text
import datetime, math, re
import modules.globals as sg

TEXTS = ('capa_desc', 'capa_effet', 'capa_tour', 'capa_portee', 'nb_att_tour', 'vit_dep', 'vlc', 'vole', 'att_dist',
         'att_mag', 'dla', 'sang_froid', 'chargement', 'bonus_malus')


def _members(coterie):
    profile, events, view = coterie_sharers(coterie)
    return events, events | view


def proprietaires(coterie, ids):
    """[{id, nom}] : le propriétaire de ces suivants, s'il partage ses événements avec la coterie (même règle que mob_fiche et carte).
    La fiche d'un membre ne suffit pas : elle contient aussi ce que lui ont appris ses autres coteries."""
    events, members = _members(coterie)
    q = sg.db.session.query(MobPrivate).filter(MobPrivate.viewer_id.in_(members), MobPrivate.mob_id.in_(ids), MobPrivate.owner_id.in_(events))
    return [{'id': m.mob_id, 'nom': '%s (%d)' % (m.owner.nom, m.owner_id)} for m in q.distinct(MobPrivate.mob_id).order_by(MobPrivate.mob_id, MobPrivate.last_seen_at.desc().nullslast())]


def vrais_noms(ids):
    """{id: (nom, âge)} de ceux dont on connaît le vrai nom"""
    q = sg.db.session.query(Mob.id, Mob.nom, Mob.age).filter(Mob.id.in_(ids)) if ids else []
    return {i: (nom.split(' [')[0], age) for i, nom, age in q if rang_nom(nom) == 2}   # sans le surnom d'un suivant


def recent_mobs(coterie, limit=25, days=10):
    """Monstres des événements récents des membres (combats, CdM), du plus récent au plus ancien : [(id, nom, âge)]."""
    events, _ = _members(coterie)
    if not events:
        return []
    rows = sg.db.session.execute(sql_text("""
        select m.id, g.nom, m.age from (
            select x.mob_id, max(x.time) t from (
                select case when b.def_id > 300000 then b.def_id else b.att_id end mob_id, e.time
                  from sciz.event e join sciz.event_battle b on b.id = e.id
                 where e.owner_id = any(:m) and e.time > now() - make_interval(days => :d) and (b.def_id > 300000 or b.att_id > 300000)
                union all
                select c.mob_id, e.time from sciz.event e join sciz.event_cdm c on c.id = e.id
                 where e.owner_id = any(:m) and e.time > now() - make_interval(days => :d)) x
             group by x.mob_id order by t desc limit :l) r
        join sciz.being_mob m on m.id = r.mob_id join sciz.being g on g.id = m.id order by r.t desc"""),
        {'m': list(events), 'd': days, 'l': limit}).fetchall()
    return [tuple(r) for r in rows]


def recent_beings(coterie, limit=25, days=10):
    """Trõlls et monstres des événements récents des membres (l'autre camp d'un combat, CdM, AA), du plus récent
    au plus ancien : [(id, nom, âge ou None)]."""
    events, _ = _members(coterie)
    if not events:
        return []
    rows = sg.db.session.execute(sql_text("""
        select g.id, g.nom, m.age from (
            select x.bid, max(x.time) t from (
                select case when b.att_id = e.owner_id then b.def_id else b.att_id end bid, e.time
                  from sciz.event e join sciz.event_battle b on b.id = e.id
                 where e.owner_id = any(:m) and e.time > now() - make_interval(days => :d)
                union all
                select c.mob_id, e.time from sciz.event e join sciz.event_cdm c on c.id = e.id
                 where e.owner_id = any(:m) and e.time > now() - make_interval(days => :d)
                union all
                select a.troll_id, e.time from sciz.event e join sciz.event_aa a on a.id = e.id
                 where e.owner_id = any(:m) and e.time > now() - make_interval(days => :d)) x
             where x.bid is not null group by x.bid order by t desc limit :l) r
        join sciz.being g on g.id = r.bid left join sciz.being_mob m on m.id = r.bid where g.nom is not null order by r.t desc"""),
        {'m': list(events), 'd': days, 'l': limit}).fetchall()
    return [tuple(r) for r in rows]


def search_mobs(coterie, text, limit=25):
    """Recherche parmi les monstres des événements récents de la coterie (nom contenant chaque mot tapé, ou
    numéro commençant par les chiffres tapés) ; un numéro complet trouve aussi un monstre connu autrement (vue).
    shortcut: limité aux 10 derniers jours d'événements, la base est trop lente pour chercher dans toutes les vues."""
    text = (text or '').strip()
    words = [w for w in (sg.flatten(p) for p in re.split(r'\W+', text)) if w]
    if not words:
        return []
    cands = recent_mobs(coterie, 1000)
    if text.isdigit():
        out = [r for r in cands if str(r[0]).startswith(text)]
        if len(text) >= 7 and not any(r[0] == int(text) for r in out):
            _, members = _members(coterie)
            mob = sg.db.session.get(Mob, int(text))
            if mob is not None and members and sg.db.session.query(MobPrivate.mob_id).filter(
                    MobPrivate.mob_id == mob.id, MobPrivate.viewer_id.in_(members)).first():
                out.insert(0, (mob.id, mob.nom, mob.age))
    else:
        out = [r for r in cands if all(w in sg.flatten((r[1] or '') + ' ' + (r[2] or '')) for w in words)]
    return out[:limit]


def mob_fiche(coterie, mob_id):
    """Ce que la coterie sait du monstre : dict, ou None si aucun membre ne le connaît."""
    mob = sg.db.session.get(Mob, mob_id)
    events, members = _members(coterie)
    rows = sg.db.session.query(MobPrivate).filter(MobPrivate.mob_id == mob_id, MobPrivate.viewer_id.in_(members)).all() if members else []
    if mob is None or not rows:
        return None
    cdm = [r for r in rows if r.viewer_id in events]
    f = {'mob': mob}
    # Fourchettes les plus serrées des CdM des membres, puis ce que leurs fiches précisent encore (CdM reçues par une autre coterie)
    lues = sg.db.session.execute(cdms_du_monstre(mob_id, events)).mappings().all() if events else []
    for a in RANGES:
        base = recoupe([(c['mob_age'], c[a + '_min'], c[a + '_max']) for c in lues])
        f[a] = recoupe([(None, *base)] + [(None, getattr(r, a + '_min'), getattr(r, a + '_max')) for r in cdm])
    latest = sorted((r for r in cdm if r.last_event_update_at), key=lambda r: r.last_event_update_at, reverse=True)
    for a in TEXTS + ('blessure',):
        f[a] = next((getattr(r, a) for r in latest if getattr(r, a) is not None), None)
    f['maj'] = latest[0].last_event_update_at if latest else None
    # PV restants estimés d'après la blessure (même calcul que MobPrivate.vie_min / vie_max)
    b, (pmin, pmax) = f['blessure'], f['pdv']
    f['vie'] = None if b is None else (pmin, pmax) if b == 0 else (
        math.floor(pmin * (100 - min(100, b + 5)) / 100) if pmin is not None else None,
        math.ceil(pmax * (100 - max(1, b - 4)) / 100) if pmax is not None else None)
    seen = sorted((r for r in rows if r.pos_x is not None and r.last_seen_at and r.last_seen_by in members),
                  key=lambda r: r.last_seen_at, reverse=True)
    f['pos'] = (seen[0].pos_x, seen[0].pos_y, seen[0].pos_n, seen[0].last_seen_at, seen[0].last_seen_by, seen[0].last_seen_with) if seen else None
    # Propriétaire d'un suivant : seulement s'il est de la coterie, le plus récemment connu
    suivi = max((r for r in rows if r.owner_id in events), key=lambda r: r.last_seen_at or datetime.datetime.min, default=None)
    f['proprietaire'] = '%s (%d)' % (suivi.owner.nom, suivi.owner_id) if suivi else None
    f['aggro'] = None if mob.mort else aggro_retenue([r.aggro for r in cdm if r.aggro])
    return f
