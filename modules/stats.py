#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Statistiques des pages « Stats » et « Mes stats ».
sciz.stat_jour : compteurs par jour. Clés : « evt » (tous les événements du jour, sert aussi de marqueur de jour rempli),
« evt:<sciz_type> », « mh » (appels MountyHall), « stat_troll » (minute du dernier calcul des deux tables suivantes).
sciz.stat_troll et sciz.stat_troll_detail : activité par trõll et par jour (voir remplir)."""

# IMPORTS
from dateutil.relativedelta import relativedelta
from sqlalchemy import text
import datetime
import modules.globals as sg

UPSERT = ('insert into sciz.stat_jour (jour, cle, n) values (:j, :c, :n) '
          'on conflict (jour, cle) do update set n = excluded.n')
CHUNK = datetime.timedelta(days=92)
JOURS_APPELS = 30   # historique des appels MountyHall conservé par trõll


def fill_days(session):
    """Remplit les jours passés pas encore comptés (événements et appels MountyHall).
    Le premier passage remonte au premier événement : plusieurs minutes."""
    today = datetime.date.today()
    last = session.execute(text("select max(jour) from sciz.stat_jour where cle = 'evt'")).scalar()
    if last is None:
        first = session.execute(text('select min(time) from sciz.event')).scalar()
        if first is None:
            return
        start = first.date()
    else:
        start = last + datetime.timedelta(days=1)
    while start < today:
        end = min(start + CHUNK, today)
        p = {'a': start, 'b': end}
        rows = {}
        for d, t, n in session.execute(text('select time::date, sciz_type, count(*) from sciz.event '
                                            'where time >= :a and time < :b group by 1, 2'), p):
            rows[(d, 'evt:%s' % t)] = n
            rows[(d, 'evt')] = rows.get((d, 'evt'), 0) + n
        for d, n in session.execute(text('select time::date, count(*) from sciz.user_mh_call '
                                          'where time >= :a and time < :b group by 1'), p):
            rows[(d, 'mh')] = n
        d = start
        while d < end:
            rows.setdefault((d, 'evt'), 0)   # marqueur : jour compté, même vide
            d += datetime.timedelta(days=1)
        session.execute(text(UPSERT), [{'j': d, 'c': c, 'n': n} for (d, c), n in rows.items()])
        session.commit()
        start = end


def purge_mh_calls(session):
    """Efface les appels MountyHall de plus de JOURS_APPELS jours. Leur nombre reste compté : par jour dans stat_jour,
    par trõll dans user.nb_mh_calls_purges (même requête que l'effacement : ni perte, ni double compte)."""
    fill_days(session)
    n = session.execute(text('with d as (delete from sciz.user_mh_call where time < :a returning user_id), '
                             'c as (select user_id, count(*) n from d group by 1), '
                             'u as (update sciz.user set nb_mh_calls_purges = nb_mh_calls_purges + c.n from c where id = c.user_id) '
                             'select count(*) from d'),
                        {'a': _midnight(datetime.date.today() - datetime.timedelta(days=JOURS_APPELS))}).scalar()
    session.commit()
    return n


def _midnight(d):
    return datetime.datetime.combine(d, datetime.time())


def _count(session, keys, live_sql, live_params, a, b):
    """Total sur [a, b[ : jours entiers passés depuis stat_jour, début et fin de période en direct."""
    today0 = _midnight(datetime.date.today())
    a_c = _midnight(a.date()) if a == _midnight(a.date()) else _midnight(a.date() + datetime.timedelta(days=1))
    cut = min(_midnight(b.date()), today0)

    def live(x, y):
        if x >= y:
            return 0
        return session.execute(text(live_sql), {**live_params, 'x': x, 'y': y}).scalar() or 0

    if a_c >= cut:
        return live(a, b)
    stat = session.execute(text('select coalesce(sum(n), 0) from sciz.stat_jour where jour >= :a and jour < :b and cle = any(:k)'),
                           {'a': a_c.date(), 'b': cut.date(), 'k': keys}).scalar()
    return live(a, a_c) + int(stat) + live(cut, b)


def events(session, a, b, types):
    if types:
        return _count(session, ['evt:' + t for t in types],
                      'select count(*) from sciz.event where time >= :x and time < :y and sciz_type = any(:t)', {'t': types}, a, b)
    return _count(session, ['evt'], 'select count(*) from sciz.event where time >= :x and time < :y', {}, a, b)


def mh_calls(session, a, b):
    jour, reste = _midnight(b.date()), 0
    if b > jour and b.date() <= datetime.date.today() - datetime.timedelta(days=JOURS_APPELS):
        # appels de ce jour effacés : sa dernière fraction est estimée au prorata du total du jour
        reste = round(_count(session, ['mh'], 'select 0', {}, jour, jour + datetime.timedelta(days=1)) * (b - jour) / datetime.timedelta(days=1))
        b = jour
    return reste + _count(session, ['mh'], 'select count(*) from sciz.user_mh_call where time >= :x and time < :y', {}, a, b)


STEP = {'jour': relativedelta(days=1), 'semaine': relativedelta(weeks=1), 'mois': relativedelta(months=1), 'annee': relativedelta(years=1)}


def periods(gran, debut, now=None):
    """(début, fin effective, début précédent, fin précédente) : la période en cours s'arrête à maintenant,
    la précédente couvre la même durée depuis son début."""
    now = now or datetime.datetime.now()
    start = _midnight(debut)
    end = min(start + STEP[gran], now)
    prev = start - STEP[gran]
    return start, end, prev, min(prev + (end - start), start)


# ACTIVITÉ PAR TRÕLL ET PAR JOUR
# Nom d'un monstre sans déterminant, âge ni marque : « un Incube [Novice] 1312 » -> « Incube »
def _nom(meta, nom):
    return r"coalesce(%s, regexp_replace(regexp_replace(%s, '^(un|une|Un|Une) ', ''), ' *\[.*$', ''))" % (meta, nom)


_SOURCE = r"""
with ev as materialized (
    select id, owner_id, time, time::date as jour, coalesce(px, 0) as px, sciz_type
    from sciz.event where time >= :a and time < :b and owner_id is not null),
c as materialized (
    select ev.owner_id, ev.time, ev.jour, ev.px, b.def_id, b.soin,
        b.att_id = ev.owner_id as auteur,
        b.att_id = ev.owner_id and b.def_id is distinct from ev.owner_id as agit,
        b.def_id = ev.owner_id and b.att_id is distinct from ev.owner_id as subit,
        b.def_id = ev.owner_id as cible,
        coalesce(b.vie <= 0, false) as mort,
        b.esq >= b.att as esquive,
        case when b.flag_resist or b.resi <= b.sr then true when b.sr is not null and b.resi is not null then false end as resiste,
        case when b.esq >= b.att then null else coalesce(b.pdv, b.deg) end as pv,
        cm.id is not null as connue,
        left(coalesce(cm.nom, case trim(split_part(b.type, ' : ', 1)) when 'Attaquer' then 'Attaque normale' when 'Charge' then 'Charger'
            when 'Utilisation' then 'Potion ou parchemin' when 'Déclenchement du piège' then 'Piège' when 'Déclenchement de piège' then 'Piège' else trim(split_part(b.type, ' : ', 1)) end), 100) as capa,
        dm.id is not null as sur_monstre,
        """ + _nom('dmm.nom', 'b.def_nom') + r""" || coalesce(' [' || nullif(dm.age, '') || ']', '') as cible_nom,
        case when am.id is not null then """ + _nom('amm.nom', 'b.att_nom') + r""" when b.att_id is not null then 'Un trõll'
            else trim(b.type) end as auteur_nom
    from ev join sciz.event_battle b on b.id = ev.id
    left join sciz.capa_meta cm on cm.id = b.capa_meta_id
    left join sciz.being_mob dm on dm.id = b.def_id left join sciz.being_mob_meta dmm on dmm.id = dm.metamob_id
    left join sciz.being_mob am on am.id = b.att_id left join sciz.being_mob_meta amm on amm.id = am.metamob_id)
"""

_TROLL = _SOURCE + r"""
select e.*, coalesce(c.tues, 0) as tues, coalesce(c.morts, 0) as morts, coalesce(c.degats, 0) as degats, coalesce(c.subis, 0) as subis,
    coalesce(c.soins, 0) as soins, coalesce(c.att, 0) as att, coalesce(c.att_esq, 0) as att_esq, coalesce(c.def, 0) as def,
    coalesce(c.def_esq, 0) as def_esq, coalesce(c.sorts, 0) as sorts, coalesce(c.sorts_resi, 0) as sorts_resi,
    coalesce(c.pouv, 0) as pouv, coalesce(c.pouv_resi, 0) as pouv_resi, coalesce(u.dla_depassees, 0) as dla_depassees,
    u.heures, c.max_coup, c.max_coup_nom, c.max_recu, c.max_recu_nom
from (select owner_id as troll_id, jour, count(*) as evts, sum(px) as px from ev group by 1, 2) e
left join (
    select owner_id, jour,
        count(distinct def_id) filter (where agit and mort and sur_monstre) as tues,
        count(distinct time) filter (where cible and mort) as morts,
        sum(pv) filter (where agit) as degats, sum(pv) filter (where subit) as subis, sum(soin) as soins,
        count(esquive) filter (where agit) as att, count(*) filter (where agit and esquive) as att_esq,
        count(esquive) filter (where subit) as def, count(*) filter (where subit and esquive) as def_esq,
        count(resiste) filter (where agit) as sorts, count(*) filter (where agit and resiste) as sorts_resi,
        count(resiste) filter (where subit) as pouv, count(*) filter (where subit and resiste) as pouv_resi,
        max(pv) filter (where agit) as max_coup,
        (array_agg(capa || ' sur ' || case when sur_monstre then cible_nom else 'un trõll' end order by pv desc) filter (where agit and pv > 0))[1] as max_coup_nom,
        max(pv) filter (where subit) as max_recu,
        (array_agg(auteur_nom || ' (' || capa || ')' order by pv desc) filter (where subit and pv > 0))[1] as max_recu_nom
    from c group by 1, 2) c on c.owner_id = e.troll_id and c.jour = e.jour
left join (
    select ev.owner_id, ev.jour, count(*) filter (where u.type = 'DLA dépassée') as dla_depassees,
        array_agg(extract(hour from ev.time)::smallint) filter (where u.type = 'DLA activée') as heures
    from ev join sciz.event_user u on u.id = ev.id group by 1, 2) u on u.owner_id = e.troll_id and u.jour = e.jour
"""

# Un usage = un mail (un effet de zone donne un événement par cible)
_DETAIL = _SOURCE + r"""
, tresor(motif, nom) as (values ('Identification des %', 'Identification des Trésors'), ('Télékinésie %', 'Télékinésie'), ('Mélange %', 'Mélange Magique'),
    ('Réparation%', 'Réparation'), ('Bidouille%', 'Bidouille'), ('Grattage%', 'Grattage'), ('Concassage%', 'Concassage'))
select troll_id, jour, genre, left(nom, 150) as nom, sum(n) as n, sum(tues) as tues, max(maxi) as maxi from (
    select owner_id as troll_id, jour, case when connue then 'capa' else 'autre' end as genre, capa as nom, count(distinct time) as n,
        count(distinct def_id) filter (where agit and mort) as tues, max(pv) filter (where agit) as maxi
    from c where auteur and (connue or (agit and (pv > 0 or mort))) group by 1, 2, 3, 4
    union all
    select owner_id, jour, 'tue', cible_nom, count(distinct def_id), 0, max(px) from c where agit and mort and sur_monstre group by 1, 2, 4
    union all
    select owner_id, jour, 'tueur', auteur_nom, count(distinct time), 0, null from c where subit and mort group by 1, 2, 4
    union all
    select ev.owner_id, ev.jour, 'cdm', """ + _nom('mm.nom', 'x.mob_nom') + r""", count(*), 0, null
    from ev join sciz.event_cdm x on x.id = ev.id left join sciz.being_mob m on m.id = x.mob_id left join sciz.being_mob_meta mm on mm.id = m.metamob_id group by 1, 2, 4
    union all
    select owner_id, jour, 'capa', sciz_type, count(distinct time), 0, null from ev
    where sciz_type in ('Connaissance des Monstres', 'Analyse Anatomique', 'Téléportation', 'Construire un Piège') group by 1, 2, 4
    union all
    select ev.owner_id, ev.jour, 'capa', 'Déplacement Eclair', count(distinct ev.time), 0, null
    from ev join sciz.event_move x on x.id = ev.id where x.type = 'Déplacement Éclair' group by 1, 2
    union all
    select ev.owner_id, ev.jour, 'capa', t.nom, count(distinct ev.time), 0, null
    from ev join sciz.event_tresor x on x.id = ev.id join tresor t on x.type like t.motif group by 1, 2, 4
    union all
    select ev.owner_id, ev.jour, 'capa', x.type, count(distinct ev.time), 0, null
    from ev join sciz.event_champi x on x.id = ev.id where x.type = 'Identification des Champignons' group by 1, 2, 4
    union all
    select ev.owner_id, ev.jour, 'capa', 'Planter un Champignon', count(distinct ev.time), 0, null
    from ev join sciz.event_champi x on x.id = ev.id where x.type like 'Jardinage%' group by 1, 2
    union all
    select ev.owner_id, ev.jour, 'capa', 'Ecriture Magique', count(distinct ev.time), 0, null
    from ev join sciz.event_user x on x.id = ev.id where x.type like 'Écriture Magique%' group by 1, 2
    union all
    select ev.owner_id, ev.jour, 'capa', 'Golemologie', count(distinct ev.time), 0, null
    from ev join sciz.event_follower x on x.id = ev.id where x.type like 'Golemologie%' group by 1, 2
) z where nom is not null group by 1, 2, 3, 4
"""

# Classements de l'onglet « Ma coterie » (genre « mesure » ; « gaffe » : PV infligés à un trõll, son numéro comme nom).
# Potion ou parchemin lancé : le mail ne donne que des D3, comptés 2 PV chacun (leur moyenne).
# Un malus compte pour la valeur de la notification, sans la multiplier par sa durée ;
# dés pour Hypnotisme, Fracassage et Paralysie, points pour les autres.
MALUS = {'esq': ('hypnotisme', r'ESQ[^-]{0,4}-(\d+)'), 'arm': ('fracassage', r'Arm[^-]{0,4}-(\d+)'), 'reg': ('rafale psychique', r'REG[^-]{0,4}-(\d+)'),
         'deg': ('faiblesse passagère', r'DEG[^-]{0,4}-(\d+)'), 'att': ('siphon des âmes', r'ATT[^-]{0,4}-(\d+)'), 'vue': ('vue troublée', r'VUE[^-]{0,4}-(\d+)'),
         'flash': ('flash aveuglant', r'Att[^-]{0,4}-(\d+)'), 'tour': ('paralysie', r'TOUR[^+]{0,4}\+(\d+)')}
_MESURES = r"""
with ev as materialized (
    select id, owner_id, time, time::date as jour, mm, rm,
        mail_subject like '%Utiliser une Potion%' as utilise,
        mail_subject ~ 'Résultat (de la Potion|du Parchemin)\s*$' as effet   -- sur soi ; « de X » : utilisé par un autre
    from sciz.event where time >= :a and time < :b and owner_id is not null and sciz_type in ('Combat', 'Déplacement')),   -- seuls mails avec MM ou RM
c as (
    select ev.id, ev.owner_id, ev.jour, lower(b.type) as type, b.soin, b.vie, b.def_id, b.capa_effet, b.deg,
        b.att_id = ev.owner_id and b.def_id is distinct from ev.owner_id as agit,
        b.def_id = ev.owner_id and b.att_id is distinct from ev.owner_id and not coalesce(b.vie <= 0, false) as survit,
        coalesce(b.esq >= b.att, false) as esquive,
        case when b.esq >= b.att then null else coalesce(b.pdv, b.deg) end as pv
    from ev join sciz.event_battle b on b.id = ev.id)
select owner_id as troll_id, jour, case when nom ~ '^\d+$' then 'gaffe' else 'mesure' end as genre, nom, sum(n) as n, 0 as tues, max(n) as maxi from (
    select owner_id, jour, 'pv1' as nom, 1 as n from c where agit and pv = 1
    union all select owner_id, jour, 'encaisse', pv from c where survit and pv > 0
    union all select owner_id, jour, 'brut', greatest(deg, pv) from c where agit and pv > 0
    union all select owner_id, jour, 'parees', 1 from c where survit and type like '%parée%' and not esquive   -- une attaque déjà esquivée compte dans def_esq
    union all select owner_id, jour, 'objets', 1 from (select distinct owner_id, jour, time from ev where utilise or (effet and not exists (   -- l'effet seul : ancien mail, ou « Utiliser » non reçu
        select 1 from ev u where u.utilise and u.owner_id = ev.owner_id and u.time between ev.time - interval '2 minutes' and ev.time + interval '2 minutes'))) o
    union all select owner_id, jour, 'mm', mm from ev
    union all select owner_id, jour, 'rm', rm from ev
    union all select owner_id, jour, 'miracule', 1 from c where survit and pv > 0 and vie <= 10
    union all select owner_id, jour, 'interpos', 1 from c where agit and type = 'interposition'
    union all select owner_id, jour, 'insultes', 1 from c where agit and type ~ '^insultes.* efficace'
    union all select owner_id, jour, 'soigne', 2 * substring(capa_effet from '(?i)PV[^-+]{0,4}\+(\d+) ?D3')::int from c where agit and def_id < 300000 and soin is null
    union all select owner_id, jour, def_id::text, coalesce(pv, 2 * substring(capa_effet from '(?i)PV[^-+]{0,4}-(\d+) ?D3')::int) from c where agit and def_id < 300000
    union all select owner_id, jour, 'soigne', soin from c where agit and soin > 0 and type like 'sacrifice%'
    union all select c.owner_id, c.jour, 'sacrifie', substring(e.mail_body from 'perdu\s+(\d+)\s+Point')::int from c join sciz.event e on e.id = c.id where agit and type like 'sacrifice%'
    union all select c.owner_id, c.jour, x.nom, substring(e.mail_body from x.motif)::int from c join sciz.event e on e.id = c.id
        join (values ('reg', 'rafale psychique', 'malus de -(\d+) points?\s+pour'), ('att', 'siphon des âmes', 'nécrose\s+de\s+(\d+)\s+point')) as x(nom, debut, motif)
        on starts_with(c.type, x.debut) where agit and coalesce(capa_effet, '') !~* '(REG|ATT)[^-]{0,4}-\d'   -- effet non lu à l'époque : il est dans le mail
    union all select e.owner_id, e.time::date, 'ramasses', 1 from sciz.event e join sciz.event_tresor t on t.id = e.id
        where e.time >= :a and e.time < :b and e.owner_id is not null and t.type = 'Ramassage' group by e.owner_id, e.time   -- un mail, un ramassage
""" + ''.join("    union all select owner_id, jour, '%s', substring(capa_effet from '%s')::int from c where agit and type like '%s%%'\n" % (k, motif, t)
             for k, (t, motif) in MALUS.items()) + """) z where n > 0 group by 1, 2, 4
"""

SOMMES = ('evts', 'px', 'tues', 'morts', 'degats', 'subis', 'soins', 'att', 'att_esq', 'def', 'def_esq',
          'sorts', 'sorts_resi', 'pouv', 'pouv_resi', 'dla_depassees')
_COLS_TROLL = 'troll_id, jour, ' + ', '.join(SOMMES) + ', heures, max_coup, max_coup_nom, max_recu, max_recu_nom'
_COLS_DETAIL = 'troll_id, jour, genre, nom, n, tues, maxi'
JOUR = datetime.timedelta(days=1)


def remplir(session, tout=False, debut=None, frais=15):
    """Recalcule l'activité par trõll, d'hier à aujourd'hui (ou depuis le dernier jour connu), sauf si elle a moins de « frais » minutes.
    tout : autorise un long rattrapage (premier remplissage : 10 à 20 minutes) ; debut : recalcule depuis ce jour.
    Un seul calcul à la fois : les autres appels passent leur tour."""
    auj = datetime.date.today()
    while True:
        if not session.execute(text('select pg_try_advisory_xact_lock(740126)')).scalar():
            return
        if debut is None:
            dernier = session.execute(text('select max(jour) from sciz.stat_troll')).scalar()
            if dernier is None and tout:
                dernier = session.execute(text('select min(time)::date from sciz.event')).scalar()
            if dernier is None or (not tout and (auj - dernier).days > 7):
                return
            debut = min(dernier, auj - JOUR)
            maj = session.execute(text("select n from sciz.stat_jour where jour = :j and cle = 'stat_troll'"), {'j': auj}).scalar()
            now = datetime.datetime.now()
            if maj is not None and now.hour * 60 + now.minute - maj < frais:
                session.commit()
                return
        fin = min(debut + 14 * JOUR, auj + JOUR)
        p = {'a': debut, 'b': fin}
        session.execute(text("set local work_mem = '32MB'"))
        for table, cols, sql in (('stat_troll', _COLS_TROLL, _TROLL), ('stat_troll_detail', _COLS_DETAIL, _DETAIL), ('stat_troll_detail', _COLS_DETAIL, _MESURES)):
            if sql is not _MESURES:   # même table que _DETAIL, déjà vidée
                session.execute(text('delete from sciz.%s where jour >= :a and jour < :b' % table), p)
            session.execute(text('insert into sciz.%s (%s) select %s from (%s) x' % (table, cols, cols, sql)), p)
        if fin > auj:
            now = datetime.datetime.now()
            session.execute(text(UPSERT), {'j': auj, 'c': 'stat_troll', 'n': now.hour * 60 + now.minute})
            session.commit()
            return
        session.commit()
        debut = fin


# LECTURE
MOYENNES = {'jour': 30, 'semaine': 12, 'mois': 12, 'annee': 100, 'tout': 0}   # périodes complètes ; années : toutes
_TRONC = {'jour': 'day', 'semaine': 'week', 'mois': 'month', 'annee': 'year'}


def _debut_periode(gran, d):
    if gran == 'semaine':
        return d - datetime.timedelta(days=d.weekday())
    return d if gran == 'jour' else d.replace(day=1) if gran == 'mois' else d.replace(month=1, day=1)


def fenetre(gran, premier, auj=None):
    """(début, fin, nombre) des périodes complètes qui servent à la moyenne ; « premier » : premier jour de données"""
    fin = _debut_periode(gran, auj or datetime.date.today())
    debut, n = fin, 0
    while n < MOYENNES[gran] and premier is not None and debut > _debut_periode(gran, premier):
        debut, n = debut - STEP[gran], n + 1
    return debut, fin, n


def _sommes(session, a, b, troll=None):
    """Totaux de stat_troll sur [a, b[. Une fin en cours de journée passée (période comparée) est calculée en direct."""
    cond, p = (' and troll_id = :t', {'t': troll}) if troll else ('', {})
    cols = ', '.join('coalesce(sum(%s), 0) as %s' % (c, c) for c in SOMMES)
    minuit, auj = _midnight(b.date()), _midnight(datetime.date.today())
    direct = minuit < b and minuit < auj
    fin = b.date() if direct or minuit == b else b.date() + JOUR
    res = dict(session.execute(text('select %s from sciz.stat_troll where jour >= :a and jour < :b%s' % (cols, cond)),
                               {'a': a.date(), 'b': fin, **p}).mappings().one())
    if direct:
        for k, v in session.execute(text('select %s from (%s) x where true%s' % (cols, _TROLL, cond)), {'a': minuit, 'b': b, **p}).mappings().one().items():
            res[k] += v
    return {k: int(v) for k, v in res.items()}


def chiffres(session, gran, a, b, pa, pb, troll=None):
    """{compteur: [période, précédente, total des périodes de la moyenne]}, nombre de ces périodes"""
    premier = session.execute(text('select min(jour) from sciz.stat_troll' + (' where troll_id = :t' if troll else '')), {'t': troll} if troll else {}).scalar()
    d, f, n = fenetre(gran, premier)
    trois = [_sommes(session, a, b, troll), _sommes(session, pa, pb, troll), _sommes(session, _midnight(d), _midnight(f), troll) if n else dict.fromkeys(SOMMES, 0)]
    return {k: [x[k] for x in trois] for k in SOMMES}, n


def _ou(a, b, troll):
    """Condition et paramètres d'une lecture de jours entiers"""
    return 'jour >= :a and jour < :b' + (' and troll_id = :t' if troll else ''), {'a': a.date(), 'b': (b - datetime.timedelta(microseconds=1)).date() + JOUR, **({'t': troll} if troll else {})}


def palmares(session, genre, a, b, troll=None, limite=10, mesure='n', nom='nom'):
    """Les noms les plus fréquents d'un genre de stat_troll_detail"""
    cond, p = _ou(a, b, troll)
    return [{'nom': r[0], 'n': int(r[1]), 'maxi': r[2]} for r in session.execute(text(
        'select %s as x, sum(%s) as s, max(maxi) from sciz.stat_troll_detail where genre = any(:g) and %s group by 1 having sum(%s) > 0 order by s desc, x limit :l'
        % (nom, mesure, cond, mesure)), {'g': genre, 'l': limite, **p})]


ESPECE = "split_part(nom, ' [', 1)"
_MASCULIN = {'Naissante': 'Naissant', 'Récente': 'Récent', 'Ancienne': 'Ancien', 'Nouvelle': 'Nouveau', 'Initiale': 'Initial', 'Ancestrale': 'Ancestral',
             'Briscarde': 'Briscard', 'Mineure': 'Mineur', 'Majeure': 'Majeur', 'Supérieure': 'Supérieur', 'Développée': 'Développé', 'Doyenne': 'Doyen', 'Mûre': 'Mûr',
             'Favorite': 'Favori', 'Accomplie': 'Accompli', 'Achevée': 'Achevé', 'Antédiluvienne': 'Antédiluvien', 'Ancètre': 'Ancêtre', 'Chef de Harde': 'Chef de harde'}


def ages(session, a, b):
    """Âges des monstres tués, au masculin"""
    res = {}
    for r in palmares(session, ['tue'], a, b, limite=200, nom="rtrim(split_part(nom, ' [', 2), ']')"):
        if r['nom']:
            x = _MASCULIN.get(r['nom'], r['nom'])
            res[x] = res.get(x, 0) + r['n']
    return [{'nom': k, 'n': v} for k, v in sorted(res.items(), key=lambda i: -i[1])][:10]


def gibier(session, a, b, troll):
    """Le monstre tué de plus haut niveau (niveau moyen des CdM du même nom et du même âge)"""
    tues = {}
    for r in palmares(session, ['tue'], a, b, troll, limite=2000):
        nom, _, age = r['nom'].partition(' [')
        for x in (nom, 'un ' + nom, 'une ' + nom):
            tues[(x, age.rstrip(']'))] = r['nom']
    if not tues:
        return None
    niveaux = [(round(niv), tues[(nom, age)]) for nom, age, niv in session.execute(text(
        'select mob_nom, mob_age, avg((niv_min + coalesce(niv_max, niv_min)) / 2.0) from sciz.event_cdm where mob_nom = any(:n) and niv_min is not null group by 1, 2'),
        {'n': sorted({k[0] for k in tues})}) if (nom, age) in tues]
    return dict(zip(('niveau', 'nom'), max(niveaux))) if niveaux else None


def heures(session, a, b, troll=None):
    """DLA activées par heure de la journée"""
    cond, p = _ou(a, b, troll)
    res = [0] * 24
    for h, n in session.execute(text('select h, count(*) from sciz.stat_troll, unnest(heures) h where %s group by 1' % cond), p):
        res[h] = n
    return res


def record(session, colonne, a, b, troll=None):
    """Plus gros coup : colonne max_coup ou max_recu"""
    cond, p = _ou(a, b, troll)
    r = session.execute(text('select %s, %s_nom, jour from sciz.stat_troll where %s and %s > 0 order by 1 desc, jour desc limit 1' % (colonne, colonne, cond, colonne)), p).first()
    return {'pv': r[0], 'nom': r[1], 'jour': r[2].isoformat()} if r else None


def courbe(session, gran, types=None, troll=None):
    """Événements de chaque période : celles de la moyenne, puis la période en cours"""
    if troll:
        source, p = 'select jour, evts as n from sciz.stat_troll where troll_id = :t', {'t': troll}
    else:
        source, p = 'select jour, n from sciz.stat_jour where cle = any(:k)', {'k': ['evt:' + t for t in types] if types else ['evt']}
    premier = session.execute(text('select min(jour) from (%s) x' % source), p).scalar()
    d, f, n = fenetre(gran, premier)
    lus = {r[0].date(): int(r[1]) for r in session.execute(text("select date_trunc('%s', jour::timestamp), sum(n) from (%s) x where jour >= :d group by 1" % (_TRONC[gran], source)), {'d': d, **p})}
    if not troll:   # stat_jour s'arrête à hier
        auj = _midnight(datetime.date.today())
        lus[f] = lus.get(f, 0) + events(session, auj, datetime.datetime.now(), types)
    res = []
    while d <= f:
        res.append({'debut': d.isoformat(), 'n': lus.get(d, 0)})
        d += STEP[gran]
    return res


def moyenne_jour(session, gran, cles):
    """Total de compteurs de stat_jour sur les périodes de la moyenne, et leur nombre"""
    p = {'k': cles}
    d, f, n = fenetre(gran, session.execute(text('select min(jour) from sciz.stat_jour where cle = any(:k)'), p).scalar())
    return int(session.execute(text('select coalesce(sum(n), 0) from sciz.stat_jour where cle = any(:k) and jour >= :d and jour < :f'), {'d': d, 'f': f, **p}).scalar()), n


# Connues de tous sans choix : données au niveau 1, ou propres à une race
CAPAS_D_OFFICE = ('Connaissance des Monstres', 'Identification des Trésors',
                  'Accélération du Métabolisme', 'Vampirisme', 'Camouflage', 'Projectile Magique', 'Botte Secrète', 'Hypnotisme',
                  'Régénération Accrue', 'Rafale Psychique', 'Balayage', 'Siphon des âmes', 'Abordement', 'Fracassage',
                  'Concassage', 'Paralysie', 'Roulade', 'Clonage')


def trolls(session):
    """Les inscrits : races, niveaux, meurtres et décès, compétences et sortilèges connus (par race)"""
    inscrits = ' from sciz.being_troll t join sciz."user" u on u.id = t.id'
    races = [dict(r) for r in session.execute(text('select t.race as nom, count(*) as n, count(*) filter (where exists (select 1 from sciz.being_troll_private_capa c '
                                                   'where c.troll_id = t.id and c.viewer_id = t.id)) as connus' + inscrits + ' where t.race is not null group by 1 order by 2 desc')).mappings()]
    niveaux = [{'nom': '60' if r[0] == 6 else '%d à %d' % (max(r[0] * 10, 1), r[0] * 10 + 9), 'n': r[1]}   # niveau maximum : 60
                for r in session.execute(text('select least(t.niv / 10, 6), count(*)' + inscrits + ' where t.niv is not null group by 1 order by 1'))]
    capas = {}
    # La maîtrise est celle du plus haut niveau connu de la compétence
    for nom, type_, race, n, total in session.execute(text(
            'select m.nom, m.type, race, count(*), sum(percent) from (select distinct on (c.troll_id, c.metacapa_id) c.metacapa_id, t.race, c.percent' + inscrits +
            ' join sciz.being_troll_private_capa c on c.troll_id = t.id and c.viewer_id = t.id where c.percent > 0 and t.race is not null '
            'order by c.troll_id, c.metacapa_id, c.niv desc) x join sciz.capa_meta m on m.id = x.metacapa_id group by 1, 2, 3')):
        capas.setdefault((nom, type_), {})[race] = [n, int(total)]
    tot = session.execute(text('select coalesce(sum(t.nb_kill), 0), coalesce(sum(t.nb_mort), 0)' + inscrits)).one()
    return {'races': races, 'niveaux': niveaux, 'meurtres': int(tot[0]), 'deces': int(tot[1]),
            'capas': [{'nom': k[0], 'type': k[1], 'races': v} for k, v in sorted(capas.items()) if k[0] not in CAPAS_D_OFFICE]}


def maitrises(session, troll):
    """{compétence: % au plus haut niveau connu}"""
    return dict(session.execute(text('select distinct on (m.nom) m.nom, c.percent from sciz.being_troll_private_capa c join sciz.capa_meta m on m.id = c.metacapa_id '
                                     'where c.troll_id = :t and c.viewer_id = :t and c.percent > 0 order by m.nom, c.niv desc'), {'t': troll}).all())


def rangs(session, a, b, troll):
    """Place du trõll parmi ceux qui ont joué sur la période : {compteur: [rang, nombre de trõlls]}"""
    cond, p = _ou(a, b, None)
    r = session.execute(text('select * from (select troll_id, count(*) over () as total, %s from sciz.stat_troll where %s group by troll_id) x where troll_id = :t'
                             % (', '.join('rank() over (order by sum(%s) desc) as %s' % (c, c) for c in ('tues', 'degats', 'px')), cond)), {**p, 't': troll}).mappings().first()
    return {c: [r[c], r['total']] for c in ('tues', 'degats', 'px')} if r else None


def serie(session, troll):
    """Plus longue série de jours consécutifs avec une DLA activée, depuis toujours"""
    r = session.execute(text('select count(*), min(jour), max(jour) from (select jour, jour - (row_number() over (order by jour))::int as g from sciz.stat_troll '
                             'where troll_id = :t and heures is not null) x group by g order by 1 desc, 3 desc limit 1'), {'t': troll}).first()
    return {'jours': r[0], 'debut': r[1].isoformat(), 'fin': r[2].isoformat()} if r else None


# STYLES DE JEU : ce que chaque style additionne. « troll » : colonnes de stat_troll ; « mesure » et « capa » : noms de stat_troll_detail
STYLES = {
    'frappe': {'troll': 'degats'},
    'tank': {'mesure': ['encaisse']},
    'esquive': {'troll': 'def_esq + s.pouv_resi', 'mesure': ['parees'], 'capa': ['Bulle Anti-Magie']},
    'protege': {'mesure': ['interpos', 'insultes'], 'capa': ['Hurlement Effrayant']},
    'soin': {'mesure': ['soigne']},
    'envoute': {'capa': ['Hypnotisme', 'Fracassage', 'Rafale Psychique', 'Faiblesse Passagère', 'Siphon des âmes', 'Vue Troublée', 'Flash Aveuglant', 'Paralysie', 'Glue', 'Baroufle']},
    'eclaire': {'capa': ['Connaissance des Monstres', 'Analyse Anatomique', 'Vision lointaine', 'Vision Accrue']},
    'ombre': {'capa': ['Camouflage', 'Invisibilité', 'Retraite', 'Voir le Caché']},
    'trappe': {'capa': ['Construire un Piège', 'Pistage']},
    'voyage': {'capa': ['Déplacement Eclair', 'Téléportation', 'Lévitation']},
    'support': {'mesure': ['objets'], 'capa': ['Mélange Magique', 'Painthure de Guerre', 'Lancer de Potions', 'Réparation', 'Bidouille', 'Grattage', 'Concassage', 'Ecriture Magique', 'Planter un Champignon']},
    'booste': {'capa': ['Augmentation des Dégâts', 'Augmentation de l´Attaque', 'Augmentation de l´Esquive', 'Accélération du Métabolisme', 'Armure Ethérée', 'Régénération Accrue', 'Bulle Magique']},
    'pille': {'mesure': ['ramasses'], 'capa': ['Identification des Trésors', 'Identification des Champignons', 'Télékinésie']},
}


def profils(session, p, membres=''):
    """{trõll: {style: [valeur, rang, nombre de pratiquants]}} sur les jours [:a, :b[ ; membres : jointure qui restreint les trõlls et leurs jours.
    Le rang se compte parmi ceux qui pratiquent le style : un petit soigneur n'est pas comparé à ceux qui ne soignent jamais."""
    noms = [(k, genre, nom) for k, v in STYLES.items() for genre in ('mesure', 'capa') for nom in v.get(genre, ())]
    sql = ' union all '.join(["select s.troll_id, '%s' as style, s.%s as n from sciz.stat_troll s %s where s.jour >= :a and s.jour < :b" % (k, v['troll'], membres) for k, v in STYLES.items() if 'troll' in v]
                             + ['select s.troll_id, x.style, s.n from sciz.stat_troll_detail s %s join unnest(cast(:sk as text[]), cast(:sg as text[]), cast(:sn as text[])) as x(style, genre, nom) '
                                'on x.genre = s.genre and x.nom = s.nom where s.jour >= :a and s.jour < :b' % membres])
    res = {}
    for t, k, n, rg, sur in session.execute(text('select troll_id, style, sum(n), rank() over (partition by style order by sum(n) desc), count(*) over (partition by style) '
                                                 'from (%s) x group by 1, 2 having sum(n) > 0' % sql), {**p, **dict(zip(('sk', 'sg', 'sn'), map(list, zip(*noms))))}):
        res.setdefault(t, {})[k] = [int(n), rg, sur]
    return res


def principaux(profil):
    """Styles d'un profil, du plus marqué au moins marqué : meilleure place parmi les pratiquants ; à égalité, le style le plus rare"""
    return sorted(profil, key=lambda k: (profil[k][1] / profil[k][2], profil[k][2]))


def resume_styles(ps, capas=()):
    """{style: {total, pratiquants, principal : trõlls dont c'est le premier style, capas : utilisations de chacune}}"""
    res = {k: {'n': 0, 'joueurs': 0, 'principal': 0, 'capas': []} for k in STYLES}
    for nom, n in capas:
        for k, v in STYLES.items():
            if nom in v.get('capa', ()):
                res[k]['capas'].append({'nom': nom, 'n': int(n)})
    for p in ps.values():
        for k, v in p.items():
            res[k]['n'] += v[0]
            res[k]['joueurs'] += 1
        res[principaux(p)[0]]['principal'] += 1
    return res


ATTAQUES_MIN = 10   # attaques reçues pour que le taux d'esquive ait un sens


def coterie(session, gran, debut, membres):
    """Onglet « Ma coterie » : totaux et classements des membres {id: début de leur partage ou None}, chacun depuis le début de son partage"""
    remplir(session)
    session.execute(text('set local statement_timeout = 20000'))
    m = {'i': list(membres), 'd': [d.date() if d else datetime.date(2000, 1, 1) for d in membres.values()]}
    source = ' from sciz.%s s join unnest(cast(:i as int[]), cast(:d as date[])) as m(id, depuis) on m.id = s.troll_id and s.jour >= m.depuis and s.troll_id = any(:i) '
    if gran == 'tout':
        a, b = _midnight(session.execute(text('select min(jour)' + source % 'stat_troll'), m).scalar() or datetime.date.today()), datetime.datetime.now()
    else:
        a, b, _, _ = periods(gran, debut)
    m.update(_ou(a, b, None)[1])
    noms = {i: '%s (%d)' % (n, i) for i, n in session.execute(text('select id, nom from sciz.being where id = any(:i)'), m)}
    cols, res, listes = ('tues', 'morts', 'degats', 'subis', 'px', 'def', 'def_esq', 'pouv_resi'), {}, {}
    for r in session.execute(text('select s.troll_id, ' + ', '.join('sum(s.%s)' % c for c in cols) + source % 'stat_troll' + 'where s.jour >= :a and s.jour < :b group by 1'), m):
        for c, n in zip(cols, r[1:]):
            res[c] = res.get(c, 0) + int(n)
            listes.setdefault(c, []).append((int(n), r[0]))
        recues, esquives = int(r[6]), int(r[7])
        if recues >= ATTAQUES_MIN:
            listes.setdefault('danse', []).append((round(100 * esquives / recues), r[0], '(%d sur %d)' % (esquives, recues)))
    for i, n in session.execute(text('select s.troll_id, sum(s.n)' + source % 'stat_troll_detail' + "where s.genre = 'gaffe' and s.nom = any(:v) and s.jour >= :a and s.jour < :b group by 1"), {**m, 'v': [str(i) for i in membres]}):
        listes.setdefault('gaffe', []).append((int(n), i))
    for i, nom, n in session.execute(text('select s.troll_id, s.nom, sum(s.n)' + source % 'stat_troll_detail' + "where s.genre = 'mesure' and s.jour >= :a and s.jour < :b group by 1, 2"), m):
        listes.setdefault(nom, []).append((int(n), i))
    brut = {i: n for n, i in listes.pop('brut', [])}
    listes['degats'] = [(n, i, '(%d avant armure)' % brut[i]) if i in brut else (n, i) for n, i in listes.get('degats', [])]
    usages = session.execute(text('select s.nom, s.troll_id, sum(s.n)' + source % 'stat_troll_detail' + "where s.genre = 'capa' and s.jour >= :a and s.jour < :b group by 1, 2 order by 3 desc, 2"), m).all()
    capas, premiers = {}, {}
    for nom, i, n in usages:
        capas[nom] = capas.get(nom, 0) + int(n)
        premiers.setdefault(nom, (i, int(n)))
        listes.setdefault('capa:' + nom, []).append((int(n), i))
    ps = profils(session, m, 'join unnest(cast(:i as int[]), cast(:d as date[])) as m(id, depuis) on m.id = s.troll_id and s.jour >= m.depuis and s.troll_id = any(:i)')
    for i, profil in ps.items():
        for k, v in profil.items():
            listes.setdefault('style:' + k, []).append((v[0], i))
    return {'periode': {'debut': a.isoformat(), 'fin': b.isoformat()}, 'membres': len(membres), 'totaux': res,
            'styles': resume_styles(ps, sorted(capas.items(), key=lambda x: -x[1])), 'profils': [{'id': i, 'nom': noms.get(i, str(i)), 'styles': ps.get(i, {})} for i in membres],
            'classements': {k: [{'nom': noms.get(x[1], str(x[1])), 'n': x[0], 'detail': ' ' + x[2] if len(x) > 2 else ''} for x in sorted(v, reverse=True) if x[0]] for k, v in listes.items()}
            | {'capas': [{'nom': '%s : %s' % (c, noms.get(i, str(i))), 'n': n} for c, (i, n) in sorted(premiers.items(), key=lambda x: -x[1][1])]}}


def page(session, gran, debut, types=None, troll=None):
    """Contenu de « Stats » (troll None) ou de « Mes stats » pour une période ; « tout » : depuis le début, sans comparaison ni moyenne"""
    remplir(session)
    session.execute(text('set local statement_timeout = 20000'))
    if gran == 'tout':
        premier = session.execute(text('select min(jour) from sciz.stat_troll' + (' where troll_id = :t' if troll else '')), {'t': troll} if troll else {}).scalar()
        a = pa = pb = _midnight(premier or datetime.date.today())
        b = datetime.datetime.now()
    else:
        a, b, pa, pb = periods(gran, debut)
    ch, n = chiffres(session, gran, a, b, pa, pb, troll)
    maj = session.execute(text("select n from sciz.stat_jour where jour = :j and cle = 'stat_troll'"), {'j': datetime.date.today()}).scalar()
    res = {
        'periode': {'debut': a.isoformat(), 'fin': b.isoformat()}, 'precedente': {'debut': pa.isoformat(), 'fin': pb.isoformat()},
        'maj': None if maj is None else '%02dh%02d' % divmod(maj, 60), 'moyenne_sur': n,
        'chiffres': ch, 'heures': heures(session, a, b, troll), 'courbe': courbe(session, 'annee' if gran == 'tout' else gran, types, troll),
        'tues': palmares(session, ['tue'], a, b, troll, nom=ESPECE), 'tueurs': palmares(session, ['tueur'], a, b, troll),
        'coup': record(session, 'max_coup', a, b, troll),
    }
    jours = _ou(a, b, None)[1]
    ps = profils(session, jours)
    if troll:
        total = session.execute(text('select coalesce(sum(evts), 0), min(jour) from sciz.stat_troll where troll_id = :t'), {'t': troll}).one()
        m = maitrises(session, troll)
        res.update(total={'n': int(total[0]), 'depuis': total[1].isoformat() if total[1] else None}, gibier=gibier(session, a, b, troll), recu=record(session, 'max_recu', a, b, troll),
                   capas=[{**c, 'maitrise': m.get(c['nom'])} for c in palmares(session, ['capa'], a, b, troll)], tous=_sommes(session, a, b),
                   styles=ps.get(troll, {}), rangs=rangs(session, a, b, troll), serie=serie(session, troll))
    else:
        evt, mh = [c['n'] for c in res['courbe'][:-1]], moyenne_jour(session, gran, ['mh'])
        capas = [(c['nom'], c['n']) for c in palmares(session, ['capa'], a, b, limite=200)]
        res.update(styles=resume_styles(ps, capas), actifs=len(ps), evenements=[events(session, a, b, types), events(session, pa, pb, types), sum(evt), 0 if gran == 'tout' else len(evt)],
                   appels_mh=[mh_calls(session, a, b), mh_calls(session, pa, pb), *mh],
                   ages=ages(session, a, b), cdm=palmares(session, ['cdm'], a, b), armes=palmares(session, ['capa', 'autre'], a, b, mesure='tues'))
    return res


if __name__ == '__main__':
    # Auto-vérification des périodes (sans base)
    n = datetime.datetime(2026, 12, 15, 21, 0)
    s, e, p, pe = periods('mois', datetime.date(2026, 12, 1), n)
    assert (s, e, p, pe) == (datetime.datetime(2026, 12, 1), n, datetime.datetime(2026, 11, 1), datetime.datetime(2026, 11, 15, 21, 0))
    s, e, p, pe = periods('mois', datetime.date(2026, 3, 1), n)
    assert (e, p, pe) == (datetime.datetime(2026, 4, 1), datetime.datetime(2026, 2, 1), datetime.datetime(2026, 3, 1))
    s, e, p, pe = periods('jour', datetime.date(2026, 12, 15), n)
    assert (p, pe) == (datetime.datetime(2026, 12, 14), datetime.datetime(2026, 12, 14, 21, 0))
    d = datetime.date
    assert fenetre('mois', d(2021, 1, 1), d(2026, 12, 17)) == (d(2025, 12, 1), d(2026, 12, 1), 12)
    assert fenetre('mois', d(2026, 10, 20), d(2026, 12, 17)) == (d(2026, 10, 1), d(2026, 12, 1), 2)
    assert fenetre('annee', d(2021, 1, 1), d(2026, 12, 17)) == (d(2021, 1, 1), d(2026, 1, 1), 5)
    assert fenetre('semaine', d(2021, 1, 1), d(2026, 12, 17)) == (d(2026, 9, 21), d(2026, 12, 14), 12)
    assert principaux({'frappe': [900, 50, 100], 'soin': [20, 5, 10], 'voyage': [3, 40, 40]}) == ['soin', 'frappe', 'voyage']   # à égalité, le plus rare
    r = resume_styles({1: {'soin': [20, 1, 2]}, 2: {'soin': [5, 2, 2], 'frappe': [9, 1, 1]}}, [('Camouflage', 4)])
    assert (r['soin']['n'], r['soin']['joueurs'], r['soin']['principal'], r['frappe']['principal'], r['ombre']['capas']) == (25, 2, 1, 1, [{'nom': 'Camouflage', 'n': 4}])
    import re
    for k, ex in (('esq', 'ESQ -40D6'), ('arm', 'concentration de 8 %.\n - Arm : -22D3.'), ('reg', 'REG -21'), ('deg', 'DEG : -11'), ('att', 'ATT -26'), ('vue', 'VUE : -9'),
                  ('flash', 'Att : -9 | Esq : -9 | Vue : -9'), ('tour', 'TOUR +99D3 min')):
        assert re.search(MALUS[k][1], ex)[1] == re.search(r'[-+](\d+)', ex)[1], k
    assert fenetre('jour', None) [2] == 0 and fenetre('mois', d(2026, 12, 3), d(2026, 12, 17))[2] == 0
    print('OK')
