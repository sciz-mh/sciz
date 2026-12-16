#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Statistiques admin : compteurs par jour dans sciz.stat_jour.
Clés : « evt » (tous les événements du jour, sert aussi de marqueur de jour rempli),
« evt:<sciz_type> », « mh » (appels MountyHall)."""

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


if __name__ == '__main__':
    # Auto-vérification des périodes (sans base)
    n = datetime.datetime(2026, 12, 15, 21, 0)
    s, e, p, pe = periods('mois', datetime.date(2026, 12, 1), n)
    assert (s, e, p, pe) == (datetime.datetime(2026, 12, 1), n, datetime.datetime(2026, 11, 1), datetime.datetime(2026, 11, 15, 21, 0))
    s, e, p, pe = periods('mois', datetime.date(2026, 3, 1), n)
    assert (e, p, pe) == (datetime.datetime(2026, 4, 1), datetime.datetime(2026, 2, 1), datetime.datetime(2026, 3, 1))
    s, e, p, pe = periods('jour', datetime.date(2026, 12, 15), n)
    assert (p, pe) == (datetime.datetime(2026, 12, 14), datetime.datetime(2026, 12, 14, 21, 0))
    print('OK')
