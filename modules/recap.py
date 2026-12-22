#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""/sciz recap : PV restants estimés d'un trõll ou d'un monstre, d'après les événements de la coterie.

Frappes et soins des membres, régénération à chaque activation (un déplacement vu, ou une action du monstre
sur un membre, au moins une durée de tour minimale après la précédente), malus de régénération des mails,
CdM et AA pour recaler (même lecture de la blessure que MobPrivate.vie_min / vie_max)."""

import math, re, datetime

JOURS = 7                 # fenêtre d'événements
TOUR_TROLL = (12, 12)     # shortcut: durée de tour d'un trõll hors coterie inconnue, 12 h supposées ; la lire dans ses AA si un jour elles la donnent
MALUS_REG = re.compile(r"malus\s+de\s+-(\d+)\s+points?\s+pour\s+(?:sa|ses)\s+(?:(\w+)\s+)?prochaines?\s+régénérations?", re.I)
NOMBRES = {'deux': 2, 'trois': 3, 'quatre': 4, 'cinq': 5, 'six': 6}
ARTICLE = re.compile(r"^(?:(?:une?|l[ea])\s+|l')", re.I)


def blessure_vie(b, pmin, pmax):
    """PV restants d'après une blessure en %, comme MobPrivate.vie_min / vie_max"""
    if b == 0:
        return pmin, pmax
    return (math.floor(pmin * (100 - min(100, b + 5)) / 100) if pmin is not None else None,
            math.ceil(pmax * (100 - max(1, b - 4)) / 100) if pmax is not None else None)


def paire(p):
    """(min, max) d'une fourchette dont une borne peut manquer, None si les deux manquent"""
    a, b = p or (None, None)
    a, b = (a if a is not None else b), (b if b is not None else a)
    return (a, b) if a is not None else None


def malus_reg(body):
    """[(valeur, nombre de régénérations)] lus dans le mail"""
    return [(int(v), int(n) if n and n.isdigit() else NOMBRES.get((n or '').lower(), 1)) for v, n in MALUS_REG.findall(body or '')]


def sans_article(nom):
    return ARTICLE.sub('', (nom or '').strip())


def estime(faits, pv_max, reg, tour, now):
    """faits : [{'t', 'texte', 'genre', ...}] dans l'ordre, genre parmi
         blessure (b, pdv : PV max de la CdM ou de l'AA), vie (v : PV exacts), coup (pdv, malus, mort), soin (pdv), activite, mort.
       pv_max : (min, max) ou None ; reg : (D3 min, D3 max) ou None ; tour : (h min, h max) ou None.
       Renvoie (lignes [(t, texte)], état)."""
    lo = hi = None
    suppose = False
    if pv_max and pv_max[0] is not None and pv_max[1] is not None:
        lo, hi, suppose = pv_max[0], pv_max[1], True   # pleine santé supposée jusqu'à la première CdM, AA ou valeur exacte
    malus, last, mort, lignes = [], None, None, []
    # Lignes à partir de la première blessure connue (coup, CdM ou AA blessée) : avant, la cible est supposée pleine
    debut = next((i for i, f in enumerate(faits) if f['genre'] in ('vie', 'mort') or f['genre'] == 'blessure' and f['b']
                  or f['genre'] == 'coup' and (f.get('pdv') or f.get('mort') or f.get('v') is not None)), len(faits))

    def borne():
        nonlocal lo, hi
        if lo is None:
            return
        cap = pv_max[1] if pv_max and pv_max[1] is not None else None
        hi = max(0, hi if cap is None else min(hi, cap))
        lo = max(0, min(lo, hi, pv_max[0] if pv_max and pv_max[0] is not None else lo))

    def gain():
        m = sum(v for v, _ in malus)
        return (max(0, reg[0] - m), max(0, 3 * reg[1] - m)) if reg else None, m

    for i, f in enumerate(faits):
        texte, g = f['texte'], f['genre']
        avant = (lo, hi)
        if g == 'blessure':
            a, b = blessure_vie(f['b'], *(f.get('pdv') or pv_max or (None, None)))
            if a is not None and b is not None:
                if lo is None or suppose or max(lo, a) > min(hi, b):
                    lo, hi = a, b
                else:
                    lo, hi = max(lo, a), min(hi, b)
                suppose = False
        elif g == 'vie':
            lo = hi = f['v']
            suppose = False
        elif g == 'coup':
            if f.get('pdv'):
                texte += ' : -%d' % f['pdv']
                if lo is not None:
                    lo, hi = lo - f['pdv'], hi - f['pdv']
            for v, n in f.get('malus') or []:
                texte += ' (REG -%d' % v + (' ×%d)' % n if n > 1 else ')')
                malus.append([v, n])
            if f.get('v') is not None:
                lo = hi = f['v']
                suppose = False
            if f.get('mort'):
                mort = f
        elif g == 'soin':
            texte += ' : +%d' % f['pdv']
            if lo is not None:
                lo, hi = lo + f['pdv'], hi + f['pdv']
        elif g == 'activite':
            if tour is None:
                continue   # trõll membre : ses PV viennent de ses mails, ses actions n'apprennent rien
            if last is not None and f['t'] - last < datetime.timedelta(hours=tour[0]):
                continue   # même tour : ce que fait la cible n'importe pas, seule sa réactivation compte
            last = f['t']
            (a, b), m = gain() if reg else ((0, 0), 0)
            texte = 'Réactivé (%s)' % texte
            if reg:
                texte += ' : +%d' % a + ('-%d' % b if b != a else '') + (' (REG -%d)' % m if m else '')
                if lo is not None:
                    lo, hi = lo + a, hi + b
            malus = [[v, n - 1] for v, n in malus if n > 1]
        elif g == 'mort':
            mort = f
        borne()
        if i < debut:
            continue
        if g == 'coup' and not (f.get('pdv') or f.get('malus') or f.get('mort') or f.get('v') is not None) or g == 'soin' and not f['pdv']:
            continue   # coup sans effet connu (esquivé, effet sans perte de PV) : rien sur les PV
        if lo is not None and ((lo, hi) != avant or g in ('blessure', 'vie') or (g in ('coup', 'soin') and f.get('pdv'))):
            texte += ' => %d' % lo if lo == hi else ' => %d-%d' % (lo, hi)
        lignes.append((f['t'], texte))
    etat = {'lo': lo, 'hi': hi, 'suppose': suppose, 'mort': mort, 'derniere': last, 'malus': sum(v for v, _ in malus)}
    if last is not None and tour is not None and not mort:
        etat['prochaine'] = (last + datetime.timedelta(hours=tour[0]), last + datetime.timedelta(hours=tour[1]))
        if reg:
            etat['gain'], _ = gain()
    return lignes, etat


def faits(being_id, events, vus, debut):
    """Faits pour estime(), dans l'ordre : événements (Event, déjà filtrés pour la coterie) et positions vues [(t, (x, y, n))]."""
    if events:   # classes chargées ici : le calcul seul se teste sans base
        from classes.event_battle import battleEvent
        from classes.event_cdm import cdmEvent
        from classes.event_aa import aaEvent
    out = []
    for e in events:
        f = None
        if isinstance(e, cdmEvent) and e.mob_id == being_id and e.blessure is not None:
            f = {'genre': 'blessure', 'b': e.blessure, 'texte': 'CdM de %s : %d %%' % (e.owner_nom, e.blessure),
                 'pdv': (e.pdv_min, e.pdv_max) if e.pdv_min is not None and e.pdv_max is not None else None}
        elif isinstance(e, aaEvent) and e.troll_id == being_id and e.blessure is not None:
            f = {'genre': 'blessure', 'b': e.blessure, 'texte': 'AA de %s : %d %%' % (e.owner_nom, e.blessure),
                 'pdv': (e.base_pdv_min, e.base_pdv_max) if e.base_pdv_min is not None and e.base_pdv_max is not None else None}
        elif isinstance(e, battleEvent):
            cible = next((c for c in e.cibles if c['id'] == being_id), None)
            if e.att_id == being_id:
                f = {'genre': 'activite', 'action': e.type.strip(), 'cibles': [sans_article(e.def_nom)] if e.def_nom else []}
            elif cible is not None:
                pv = int(cible['pv']) if cible['pv'] and re.fullmatch(r'[-+]?\d+', cible['pv']) else 0
                f = {'genre': 'soin' if pv > 0 else 'coup', 'pdv': abs(pv), 'mort': cible['mort'],
                     'texte': e.type.strip() + ' de ' + sans_article(e.att_nom)}
            elif e.def_id == being_id:
                texte = e.type.strip() + (' de ' + sans_article(e.att_nom) if e.att_nom else '')
                if e.soin and not e.pv:
                    f = {'genre': 'soin', 'pdv': e.soin, 'texte': texte}
                else:   # pv : la perte de PV du mail, sinon les dégâts (rien d'arrêté par l'armure), comme la notification
                    f = {'genre': 'coup', 'pdv': e.pv, 'v': None if e.vie_estimee else e.vie, 'mort': e.mort, 'malus': malus_reg(e.mail_body), 'texte': texte}
        if f:
            f['t'] = e.time
            # Pouvoir de zone : un mail par membre touché, une seule action « sur X et N autres »
            meme = next((g for g in reversed(out) if g['t'] == f['t'] and g.get('action') is not None and g['action'] == f.get('action')), None)
            if meme is not None:
                meme['cibles'] += [c for c in f['cibles'] if c not in meme['cibles']]
            else:
                out.append(f)
    for f in out:
        if 'action' in f:
            c = f['cibles']
            f['texte'] = f['action'] + (' sur ' + c[0] if c else '') + (' et %d autre%s' % (len(c) - 1, 's' if len(c) > 2 else '') if len(c) > 1 else '')
    prev = None
    for t, pos in sorted(vus):
        if prev is not None and pos != prev and t >= debut:
            out.append({'t': t, 'genre': 'activite', 'texte': 'Déplacé : %d/%d/%d → %d/%d/%d' % (prev + pos)})
        prev = pos
    return sorted(out, key=lambda f: f['t'])


if __name__ == '__main__':
    T = lambda h, m=0: datetime.datetime(2026, 12, 18, 0, 0) + datetime.timedelta(hours=h, minutes=m)
    assert blessure_vie(90, 350, 370) == (17, 52) and blessure_vie(0, 350, 370) == (350, 370)
    assert malus_reg("Il aura, de plus, un malus de -27 points pour ses deux prochaines régénérations.") == [(27, 2)]
    assert malus_reg("un malus de -5 points pour sa prochaine régénération") == [(5, 1)]
    assert paire((20, None)) == (20, 20) and paire((None, None)) is None and paire(None) is None
    assert sans_article('un Mohrg [Antique]') == 'Mohrg [Antique]'
    # Le Mohrg 8074540 du 18-19/12, tué à 08h13 par un coup de 54 PV
    fx = [{'t': T(8, 58), 'texte': 'CdM', 'genre': 'blessure', 'b': 0},
             {'t': T(11, 49), 'texte': 'Mortification sur Cageux', 'genre': 'activite'},
             {'t': T(19, 8), 'texte': 'Rafale', 'genre': 'coup', 'pdv': 34, 'malus': [(32, 2)]},
             {'t': T(21, 53), 'texte': 'Vampirisme', 'genre': 'coup', 'pdv': 121},
             {'t': T(24, 14), 'texte': 'PM', 'genre': 'coup', 'pdv': 123},
             {'t': T(24, 16), 'texte': 'PM', 'genre': 'coup', 'pdv': 9},
             {'t': T(24, 34), 'texte': 'Rafale', 'genre': 'coup', 'pdv': 36, 'malus': [(27, 2)]},
             {'t': T(24, 53), 'texte': 'Mortification sur Cageux', 'genre': 'activite'},
             {'t': T(28, 44), 'texte': 'Mortification sur Cageux', 'genre': 'activite'},
             {'t': T(31, 58), 'texte': 'CdM', 'genre': 'blessure', 'b': 90}]
    lignes, e = estime(fx, (350, 370), (20, 20), (7, 9), T(32))
    assert (e['lo'], e['hi']) == (27, 48), e
    assert 54 >= e['hi'] and e['derniere'] == T(24, 53) and e['malus'] == 59 and e['prochaine'][0] == T(31, 53), e
    assert [l for _, l in lignes] == ['Rafale : -34 (REG -32 ×2) => 316-336', 'Vampirisme : -121 => 195-215', 'PM : -123 => 72-92', 'PM : -9 => 63-83',
                                      'Rafale : -36 (REG -27 ×2) => 27-47', 'Réactivé (Mortification sur Cageux) : +0-1 (REG -59) => 27-48',
                                      'CdM => 27-48'], lignes   # avant la première blessure : rien ; même tour (04h44) : rien
    assert e['gain'] == (0, 1), e
    # Valeur exacte (trõll membre) et soin plafonné au maximum
    lignes, e = estime([{'t': T(1), 'texte': 'x', 'genre': 'coup', 'pdv': 11, 'v': 188}, {'t': T(2), 'texte': 's', 'genre': 'soin', 'pdv': 80}], (235, 235), None, None, T(3))
    assert (e['lo'], e['hi']) == (235, 235) and lignes[0][1] == 'x : -11 => 188', lignes
    # Sans PV max ni CdM : seulement les dégâts
    lignes, e = estime([{'t': T(1), 'texte': 'x', 'genre': 'coup', 'pdv': 5}], None, None, None, T(2))
    assert e['lo'] is None and lignes[0][1] == 'x : -5'
    # Membre (sans durée de tour) : ses actions et les coups sans effet ne sont pas listés
    lignes, e = estime([{'t': T(1), 'texte': 'Charge', 'genre': 'activite'}, {'t': T(2), 'texte': 'Baroufle', 'genre': 'coup'}], (235, 235), None, None, T(3))
    assert lignes == [] and e['derniere'] is None, lignes
    # Déplacement vu entre deux positions
    fs = faits(1, [], [(T(1), (1, 2, -3)), (T(2), (1, 2, -3)), (T(5), (2, 2, -3))], T(0))
    assert [f['texte'] for f in fs] == ['Déplacé : 1/2/-3 → 2/2/-3'] and fs[0]['t'] == T(5), fs
    print('OK')
