#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""/sciz recap : PV restants estimés d'un trõll ou d'un monstre, d'après les événements de la coterie.

Frappes et soins des membres, régénération à chaque activation (une action du monstre sur un membre, ou un
déplacement vu au moins une durée de tour minimale après la précédente), malus de régénération des mails,
CdM et AA pour recaler (même lecture de la blessure que MobPrivate.vie_min / vie_max)."""

import math, re, datetime

JOURS = 7                 # fenêtre d'événements
SALVE = datetime.timedelta(minutes=5)   # un monstre joue tout son tour d'un coup, à un moment variable : vérifié sur 4 900 suites de 3 actions, 99,6 % durent au moins un tour
SUBI = re.compile(r'riposte|aura|contre|interpos|explosion', re.I)   # déclenché par l'attaque d'un autre : ne dit pas que le monstre a joué
TOUR_TROLL = (12, 12)     # shortcut: durée de tour d'un trõll hors coterie inconnue, 12 h supposées ; la lire dans ses AA si un jour elles la donnent
MALUS_REG = re.compile(r"malus\s+de\s+-(\d+)\s+points?\s+pour\s+(?:sa|ses)\s+(?:(\w+)\s+)?prochaines?\s+régénérations?", re.I)
PV_EFFET = re.compile(r'(immédiat\s*:[^|]*?)?\bPV\s*:\s*([-+])\s*(\d+)(?:\s*D\s*(\d+))?', re.I)   # « Effet immédiat : PV : -16 D3 », « PV : -18 »
REG_EFFET = re.compile(r'\b(?:REG|Régénération)\s*:?\s*([-+])\s*(\d+)(?!\d|\s*D)', re.I)
DUREE = re.compile(r'Durée\s*:\s*(\d+)\s+tour', re.I)
PV_MOI = re.compile(r'(?:reste\s+actuellement|avez\s+maintenant)\s+(\d+)\s+points?\s+de\s+vie', re.I)
SACRIFIE = re.compile(r'avez\s+sacrifié\s+(\d+)\s+PV', re.I)
NOMBRES = {'deux': 2, 'trois': 3, 'quatre': 4, 'cinq': 5, 'six': 6}
ARTICLE = re.compile(r"^(?:(?:une?|l[ea])\s+|l')", re.I)


def blessure_vie(b, pmin, pmax):
    """PV restants d'après une blessure en %, comme MobPrivate.vie_min / vie_max"""
    if b == 0:
        return pmin, pmax
    return (math.floor(pmin * (100 - min(100, b + 5)) / 100) if pmin is not None else None,
            pmax if pmax in (None, math.inf) else math.ceil(pmax * (100 - max(1, b - 4)) / 100))


def paire(p):
    """(min, max) d'une fourchette dont une borne peut manquer, None si les deux manquent"""
    a, b = p or (None, None)
    a, b = (a if a is not None else b), (b if b is not None else a)
    return (a, b) if a is not None else None


def paire_pv(p):
    """PV max (min, max) : « supérieurs à 200 » n'a pas de maximum, il ne faut pas lire « 200 »"""
    a, b = p or (None, None)
    return None if a is None and b is None else (a or 0, math.inf if b is None else b)


def fourchette(lo, hi):
    return '>%d' % lo if hi == math.inf else '%d' % lo if lo == hi else '%d-%d' % (lo, hi)


def malus_reg(body):
    """[(valeur, nombre de régénérations)] lus dans le mail"""
    return [(int(v), int(n) if n and n.isdigit() else NOMBRES.get((n or '').lower(), 1)) for v, n in MALUS_REG.findall(body or '')]


def effets(effet, tours=None):
    """Ce qu'un effet (potion, rune, pouvoir) change aux PV : {'pdv', 'max', 'des', 'genre'} pour un gain ou une perte immédiate,
    'malus' [(valeur, tours)] pour la régénération (négatif : bonus), 'note' pour une perte à chaque tour"""
    effet, out = effet or '', {}
    m = DUREE.search(effet)
    tours = int(m.group(1)) if m else int(tours or 0)
    m = PV_EFFET.search(effet)
    if m:
        n, d = int(m.group(3)), int(m.group(4) or 1)
        des = '%d%s' % (n, 'D%d' % d if d > 1 else '')
        if m.group(1) or not tours:
            out = {'pdv': n, 'max': n * d, 'des': des if d > 1 else None, 'genre': 'coup' if m.group(2) == '-' else 'soin'}
        else:
            out = {'note': 'PV %s%s par tour ×%d' % (m.group(2), des, tours)}
    reg = sum(int(v) * (1 if signe == '-' else -1) for signe, v in REG_EFFET.findall(effet))
    if reg:
        out['malus'] = [(reg, tours or 1)]
    return out


def texte_pv(signe, f):
    return ' : %s%s' % (signe, '%s (%d-%d)' % (f['des'], f['pdv'], f['max']) if f.get('des') else f['pdv'])


def sans_article(nom):
    return ARTICLE.sub('', (nom or '').strip())


def estime(faits, pv_max, reg, tour, now, hypotheses=True):
    """faits : [{'t', 'texte', 'genre', ...}] dans l'ordre, genre parmi
         blessure (b, pdv : PV max de la CdM ou de l'AA), vie (v : PV exacts), coup (pdv, malus, mort), soin (pdv), activite, mort ;
         pdv et max : au moins et au plus, si le mail ne donne que des dés (des) ;
         possible (n, seule, fenetre) : réactivation que personne n'a vue, ajoutée par si_reactive.
       pv_max : (min, max) ou None ; reg : (D3 min, D3 max) ou None ; tour : (h min, h max) ou None.
       hypotheses : un coup non mortel qui mène à 0 PV fait supposer une réactivation non vue, si le temps écoulé la permet.
       Renvoie (lignes [(t, texte)], état)."""
    lo = hi = None
    suppose = False
    if pv_max and pv_max[0] is not None and pv_max[1] is not None:
        lo, hi, suppose = pv_max[0], pv_max[1], True   # pleine santé supposée jusqu'à la première CdM, AA ou valeur exacte
    malus, last, mort, lignes, supposee, joue, mesure = [], None, None, [], None, False, None   # joue : last est un tour joué par un monstre ; mesure : heure de la dernière CdM, AA ou valeur exacte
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

    def reactive():
        nonlocal lo, hi, malus
        (a, b), m = gain() if reg else ((0, 0), 0)
        if lo is not None:
            lo, hi = lo + a, hi + b
        malus = [[v, n - 1] for v, n in malus if n > 1]
        return a, b, m

    def texte_gain(a, b, m):
        return ' : +%d' % a + ('-%d' % b if b != a else '') + (' (REG %+d)' % -m if m else '')

    def suppose_reactivation(f):
        """Le moins de réactivations possibles qui laissent la cible en vie après ce coup ; ne change rien si aucune ne suffit"""
        nonlocal lo, hi, malus, last, supposee, joue
        blessee, duree = faits[debut]['t'], datetime.timedelta(hours=tour[0])   # avant sa première blessure, elle n'avait rien à régénérer
        possibles = (f['t'] - blessee) // duree + 1 if f['t'] > blessee else 0
        if last is not None:
            possibles = min(possibles, (f['t'] - last) // duree)
        garde, n, gains = (lo, hi, malus), 0, [0, 0, 0]
        while n < possibles and hi <= f['pdv']:
            gains = [x + y for x, y in zip(gains, reactive())]
            borne()
            n += 1
        if hi <= f['pdv']:
            lo, hi, malus = garde
        elif n:
            tot = max(blessee, last + duree if last is not None else blessee) + (n - 1) * duree
            last, supposee, joue = tot, (tot, f['t']), False
            lignes.append((f['t'], 'Réactivation supposée%s%s => %s' % (' ×%d' % n if n > 1 else '', texte_gain(*gains), fourchette(lo, hi))))

    for i, f in enumerate(faits):
        texte, g = f['texte'], f['genre']
        if hypotheses and g == 'coup' and f.get('pdv') and not f.get('mort') and f.get('v') is None and hi is not None and hi <= f['pdv'] and reg and tour and tour[0]:
            suppose_reactivation(f)
        avant = (lo, hi)
        if g == 'blessure':
            a, b = blessure_vie(f['b'], *(f.get('pdv') or pv_max or (None, None)))
            if a is not None and b is not None:
                if hi is not None and reg and tour and tour[0] and last is not None:
                    # La cible a pu réactiver sans être vue depuis : la CdM l'inclut déjà, l'estimation ne doit pas l'écarter
                    duree, m = datetime.timedelta(hours=tour[0]), [list(x) for x in malus]
                    t = max(last + duree, mesure or last)
                    while t <= f['t']:
                        hi += max(0, 3 * reg[1] - sum(v for v, _ in m))
                        m, t = [[v, n - 1] for v, n in m if n > 1], t + duree
                mesure = f['t']
                if lo is None or suppose or max(lo, a) > min(hi, b):
                    lo, hi = a, b
                else:
                    lo, hi = max(lo, a), min(hi, b)
                suppose = False
        elif g == 'vie':
            lo = hi = f['v']
            suppose, mesure = False, f['t']
        elif g == 'coup':
            if f.get('pdv'):
                texte += texte_pv('-', f)
                if lo is not None:
                    lo, hi = lo - f.get('max', f['pdv']), hi - f['pdv']
            if f.get('mort'):
                mort = f
        elif g == 'soin':
            texte += texte_pv('+', f)
            if lo is not None:
                lo, hi = lo + f['pdv'], hi + f.get('max', f['pdv'])
        if g in ('coup', 'soin'):
            for v, n in f.get('malus') or []:
                texte += ' (REG %+d' % -v + (' ×%d)' % n if n > 1 else ')')
                malus.append([v, n])
            if f.get('note'):
                texte += ' (%s)' % f['note']
            if f.get('v') is not None:
                lo = hi = f['v']
                suppose, mesure = False, f['t']
        if g == 'activite':
            if tour is None:
                continue   # trõll membre : ses PV viennent de ses mails, ses actions n'apprennent rien
            if last is not None and f['t'] - last < (SALVE if joue and f.get('joue') else datetime.timedelta(hours=tour[0])):
                continue   # même tour : ce que fait la cible n'importe pas, seule sa réactivation compte
            last, supposee, joue = f['t'], None, f.get('joue', False)
            texte = 'Réactivé (%s)' % texte
            gains = reactive()
            if reg:
                texte += texte_gain(*gains)
        elif g == 'possible':
            gains = [0, 0, 0]
            for k in range(f['n']):
                a, b, m = reactive()
                if k or not f['seule']:   # au moins une réactivation, toutes au plus
                    lo, a = lo - a if lo is not None else None, 0
                gains = [gains[0] + a, gains[1] + b, gains[2] + m]
            if reg:
                texte += texte_gain(*gains)
        elif g == 'mort':
            mort = f
        borne()
        if i < debut:
            continue
        if g in ('coup', 'soin') and not (f.get('pdv') or f.get('malus') or f.get('note') or f.get('mort') or f.get('v') is not None):
            continue   # coup sans effet connu (esquivé, effet sans perte de PV) : rien sur les PV
        if lo is not None and ((lo, hi) != avant or g in ('blessure', 'vie') or (g in ('coup', 'soin') and f.get('pdv'))):
            texte += ' => ' + fourchette(lo, hi)
        lignes.append((f.get('fenetre', f['t']), texte))
    etat = {'lo': lo, 'hi': hi, 'suppose': suppose, 'mort': mort, 'derniere': last, 'supposee': supposee, 'mesure': mesure, 'malus': sum(v for v, _ in malus)}
    if last is not None and tour is not None and not mort:
        etat['prochaine'] = (last + datetime.timedelta(hours=tour[0]), (supposee[1] if supposee else last) + datetime.timedelta(hours=tour[1]))
        if reg:
            etat['gain'], _ = gain()
    return lignes, etat


def si_reactive(faits, etat, pv_max, reg, tour, now):
    """Même calcul si la cible a réactivé dès que possible depuis sa dernière réactivation connue, sans que personne ne le voie :
    (lignes, état), None si elle n'en a pas eu le temps. Seulement après la dernière CdM, AA ou valeur exacte, qui compte déjà les précédentes"""
    if etat['mort'] or not etat.get('prochaine') or etat['prochaine'][0] > now or not tour[0]:
        return None
    p0, p1 = etat['prochaine']
    if etat['mesure']:
        p0, p1 = max(p0, etat['mesure']), max(p1, etat['mesure'])
    t = p0
    ajouts, k = [], 0
    while t <= now:
        t_vrai = max(t, etat['supposee'][1]) if etat['supposee'] else t   # jamais avant la réactivation déjà supposée
        if ajouts and not any(ajouts[-1]['t'] < f['t'] <= t_vrai for f in faits):
            ajouts[-1]['n'] += 1
        else:
            ajouts.append({'t': t_vrai, 'genre': 'possible', 'n': 1, 'seule': not ajouts, 'fenetre': (t, p1 + k * datetime.timedelta(hours=tour[1]))})
        t, k = t + datetime.timedelta(hours=tour[0]), k + 1
    for a in ajouts:
        a['texte'] = 'Réactivation%s, non confirmée%s' % (('s possibles ×%d' % a['n'], 's') if a['n'] > 1 else (' possible', ''))
    return estime(sorted(faits + ajouts, key=lambda f: f['t']), pv_max, reg, tour, now)


def ajoute_possible(affichees, lignes, lignes_p):
    """Réactivations possibles à leur place, puis les deux estimations : « => 9-51 (si réactivé 15-69) »"""
    communes = [x for x in lignes_p if not isinstance(x[0], tuple)]
    if [t for t, _ in communes] != [t for t, _ in lignes]:
        return affichees   # les deux calculs ne se suivent plus ligne à ligne
    out, suite = [], zip(affichees, lignes)
    for t, texte in lignes_p:
        if isinstance(t, tuple):
            out.append((t, texte))
            continue
        (_, vue), (_, base) = next(suite)
        out.append((t, vue + (' (si réactivé %s)' % texte.rsplit(' => ', 1)[1] if texte != base and ' => ' in texte else '')))
    return out


def ajoute_bestiaire(lignes, lignes_b):
    """Même calcul fait avec les PV du bestiaire : « => >115 (~115-285) »"""
    return [(t, a + (' (~%s)' % b.rsplit(' => ', 1)[1] if a != b and ' => ' in b else '')) for (t, a), (_, b) in zip(lignes, lignes_b)]


def pv_bestiaire(nom, age, plus_de):
    """(PV max min, PV max max, nombre de monstres) des monstres de ce nom et de cet âge dont les PV sont connus et dépassent
    plus_de ; None s'il n'y en a pas"""
    from sqlalchemy import text as sql_text
    import modules.globals as sg
    a, b, n = sg.db.session.execute(sql_text(
        'select min(a), max(b), count(*) from (select max(pdv_min) a, min(pdv_max) b from event_cdm where mob_nom = :nom and mob_age = :age '
        'and pdv_min is not null and pdv_max is not null group by mob_id) q where a <= b and b > :p'), {'nom': nom, 'age': age, 'p': plus_de}).fetchone()
    return (max(a, plus_de), b, n) if n else None


def faits(being_id, events, vus, debut):
    """Faits pour estime(), dans l'ordre : événements (Event, déjà filtrés pour la coterie) et positions vues [(t, (x, y, n))]."""
    if events:   # classes chargées ici : le calcul seul se teste sans base
        from classes.being import Being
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
                f = {'genre': 'activite', 'action': e.type.strip(), 'cibles': [sans_article(e.def_nom)] if e.def_nom else [],
                     'joue': Being.is_mob(being_id) and not SUBI.search(e.type)}
                moi = PV_MOI.search(e.mail_body or '') if e.owner_id == being_id else None
                if moi:   # membre dont l'action change ses propres PV : Vampirisme, Régénération accrue, AM, Sacrifice, potion bue
                    perdu = SACRIFIE.search(e.mail_body)
                    f = {'genre': 'soin' if e.soin and not perdu else 'coup', 'pdv': int(perdu.group(1)) if perdu else e.soin and int(e.soin), 'v': int(moi.group(1)), 'texte': e.type.strip()}
                    if e.def_id == being_id:
                        f['malus'] = effets(e.capa_effet, e.capa_tour).get('malus')
            elif cible is not None:
                pv = int(cible['pv']) if cible['pv'] and re.fullmatch(r'[-+]?\d+', cible['pv']) else 0
                f = {'genre': 'soin' if pv > 0 else 'coup', 'pdv': abs(pv), 'mort': cible['mort'],
                     'texte': e.type.strip() + ' de ' + sans_article(e.att_nom)}
                if not cible['pv'] and not cible['resiste']:
                    f.update(effets(e.capa_effet, e.capa_tour))
            elif e.def_id == being_id:
                texte = e.type.strip() + (' de ' + sans_article(e.att_nom) if e.att_nom else '')
                if e.soin and not e.pv:
                    f = {'genre': 'soin', 'pdv': e.soin, 'texte': texte}
                else:   # pv : la perte de PV du mail, sinon les dégâts (rien d'arrêté par l'armure), comme la notification
                    f = {'genre': 'coup', 'pdv': e.pv, 'v': None if e.vie_estimee else e.vie, 'mort': e.mort, 'malus': malus_reg(e.mail_body), 'texte': texte}
                    x = effets(e.capa_effet, e.capa_tour)
                    if f['malus']:   # même malus, déjà lu dans la phrase du mail
                        x.pop('malus', None)
                    if e.pv or f['v'] is not None and x.get('genre') == 'soin':   # perte chiffrée, ou soin suivi des PV exacts : ils suffisent
                        x = {k: x[k] for k in ('malus', 'note') if k in x}
                    f.update(x)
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


def being_events_sql(being_id):
    """Événements des membres (:o) depuis :t où figure ce trõll ou ce monstre (:b), du plus récent au plus ancien (:n, :d)."""
    from classes.being import Being
    # « m » : événements récents des membres, lus dans le seul index event_owner_time. Lire chaque événement
    # du trõll dans la table event (12 Go) prenait jusqu'à 10 s.
    mob = Being.is_mob(being_id)
    src = [('event_battle', 'att_id'), ('event_battle', 'def_id'), ('event_battle', 'autre_id'),
           ('event_cdm', 'mob_id') if mob else ('event_aa', 'troll_id')]
    query = ' union '.join('select m.id, m.time from %s x join m on m.id = x.id where x.%s = :b' % z for z in src)
    if not mob:
        query += ' union select id, time from m where owner_id = :b'
    return ('with m as materialized (select id, time, owner_id from event where owner_id = any(:o) and time >= :t) '
            'select id, time from (' + query + ') q order by time desc limit :n offset :d')


RECAP_MAX = 400   # événements lus au plus pour /sciz recap

def bilan_pv(hook, being_id, jusqua=None, ligne_membre=None, bestiaire=True):
    """Bilan des PV d'un trõll ou d'un monstre pour la coterie de ce hook (dict), None si elle ne sait rien de lui.
    jusqua : événement à ne pas dépasser (alertes) ; le bestiaire, jusqu'à 30 s de lecture, n'est alors pas consulté (ni avec bestiaire=False).
    ligne_membre(statut, heure) : ligne de /sciz pv d'un membre."""
    # Chargées ici : le calcul seul se teste sans base
    from classes.being import Being
    from classes.being_mob_private import MobPrivate
    from classes.being_troll_private import TrollPrivate
    from classes.event import Event
    from classes.event_aa import aaEvent
    from sqlalchemy import text as sql_text
    import modules.globals as sg, modules.mob_lookup as mob_lookup, modules.troll_lookup as troll_lookup
    s = sg.db.session
    being = s.get(Being, being_id)
    if being is None:
        return None
    now = datetime.datetime.now() if jusqua is None else jusqua.time
    debut = now - datetime.timedelta(days=JOURS)
    mob = Being.is_mob(being_id)
    coterie = hook.coterie
    members = coterie.members_list_sharing(None, None, True, True)
    if not members:
        return None
    partages = {p.user_id: p for p in coterie.partages_actifs or []}
    ids = [r[0] for r in s.execute(sql_text(being_events_sql(being_id)), {'b': being_id, 'o': members, 't': debut, 'n': RECAP_MAX, 'd': 0})]
    events = []
    for e in s.query(Event).filter(Event.id.in_(ids)).all() if ids else []:
        text = sg.no.stringify(e, sg.no.format_for(hook.type), regroupe=not e.ligne_seule(being_id), membres=members)
        if text and text.strip() and (jusqua is None or (e.time, e.id) <= (jusqua.time, jusqua.id)) and not coterie.masque(e, text, hook.id, partages=partages, being_id=being_id):
            events.append(e)
    # Un même coup arrive dans le mail de chaque membre impliqué : une seule fois, de préférence celui de la cible (PV exacts)
    uniques = {}
    for e in sorted(events, key=lambda e: e.owner_id != being_id):
        uniques.setdefault((e.time, type(e).__name__, (getattr(e, 'type', None) or '').strip(), sans_article(getattr(e, 'att_nom', None)), getattr(e, 'def_id', None)), e)
    events = sorted(uniques.values(), key=lambda e: (e.time, e.id))
    events_m, vue = mob_lookup._members(coterie)
    r = {'nom': being.nom_complet if mob else '%s (%d)' % (being.nom, being_id), 'lien': being.link, 'pv_max': None, 'reg': None, 'tour': None, 'membre': None}
    if mob:
        f = mob_lookup.mob_fiche(coterie, being_id) or {}
        r['pv_max'], r['reg'], r['tour'] = paire_pv(f.get('pdv')), paire(f.get('reg')), paire(f.get('tour'))
        if bestiaire and jusqua is None and (r['pv_max'] is None or r['reg'] is None or r['tour'] is None):   # sans CdM de la coterie : bestiaire (même nom et même âge)
            pm, n, _ = sg.req.bestiaire_mob(being.nom, being.age)
            if n:
                r['bestiaire'] = True
                for k, a in (('pv_max', 'pdv'), ('reg', 'reg'), ('tour', 'tour')):
                    r[k] = r[k] or (paire_pv if k == 'pv_max' else paire)((getattr(pm, a + '_min'), getattr(pm, a + '_max')))
        rows = s.query(MobPrivate.last_seen_at, MobPrivate.pos_x, MobPrivate.pos_y, MobPrivate.pos_n).filter(
            MobPrivate.mob_id == being_id, MobPrivate.viewer_id.in_(vue), MobPrivate.last_seen_by == MobPrivate.viewer_id,
            MobPrivate.last_seen_at >= debut, MobPrivate.pos_x != None).all() if vue else []
    else:
        statut = next((x for x in troll_lookup.coterie_status(coterie)[0] if x['id'] == being_id), None)
        if statut is not None:
            r['membre'] = ligne_membre and ligne_membre(statut, now) or '**PV** %s/%s, au maximum' % (statut['pdv'], statut['pdv_max'])
            if statut['pdv_max']:
                r['pv_max'] = (statut['pdv_max'], statut['pdv_max'])
        aa = None if statut is not None else next((e for e in reversed(events) if isinstance(e, aaEvent) and e.troll_id == being_id), None)
        if aa is not None:
            r['pv_max'], r['reg'] = paire_pv((aa.base_pdv_min, aa.base_pdv_max)), paire((aa.base_reg_min, aa.base_reg_max))
        r['tour'] = None if statut is not None else TOUR_TROLL
        rows = s.query(TrollPrivate.last_seen_at, TrollPrivate.pos_x, TrollPrivate.pos_y, TrollPrivate.pos_n).filter(
            TrollPrivate.troll_id == being_id, TrollPrivate.viewer_id.in_(vue), TrollPrivate.last_seen_by == TrollPrivate.viewer_id,
            TrollPrivate.last_seen_at >= debut, TrollPrivate.pos_x != None).all() if vue else []
    fs = faits(being_id, events, [(t, (x, y, n)) for t, x, y, n in rows], debut)
    if not fs and r['membre'] is None:
        return None
    r['lignes'], r['etat'] = estime(fs, r['pv_max'], r['reg'], r['tour'], now)
    r['mort'] = getattr(being, 'mort', False)
    base = r['lignes']
    possible = si_reactive(fs, r['etat'], r['pv_max'], r['reg'], r['tour'], now) if jusqua is None and not r['mort'] else None
    # CdM trop vague (« supérieurs à 200 ») : seconde estimation avec les PV des mêmes monstres dans le bestiaire
    best = pv_bestiaire(being.nom, being.age, r['pv_max'][0]) if mob and bestiaire and jusqua is None and r['pv_max'] and r['pv_max'][1] == math.inf else None
    if best:
        lignes_b, etat_b = estime(fs, best[:2], r['reg'], r['tour'], now, hypotheses=False)   # mêmes lignes que l'estimation principale
        r['lignes'] = ajoute_bestiaire(r['lignes'], lignes_b)
        r['estimation'] = (etat_b['lo'], etat_b['hi']) + best
    if possible:
        r['lignes'], r['possible'] = ajoute_possible(r['lignes'], base, possible[0]), possible[1]
    return r


def heure(t, now=None):
    now = now or datetime.datetime.now()
    if isinstance(t, tuple):   # de telle heure à telle heure
        return '-'.join(heure(x, now) for x in t) if t[0] != t[1] else 'dès ' + heure(t[0], now)
    return t.strftime('%Hh%M' if t.date() == now.date() else '%d/%m %Hh%M')


def resume(r, now):
    """Lignes d'en-tête de /sciz recap : PV restants, puis prochaine réactivation"""
    import modules.globals as sg
    abr = (sg.format or {}).get(sg.CONF_FORMAT_ABREVIATIONS) or {}
    e, out = r['etat'], []
    m = r['pv_max'] if r['pv_max'] and None not in r['pv_max'] else None
    if e['mort'] or r['mort']:
        out.append('💀 **Mort**' + (' le %s (%s)' % (heure(e['mort']['t'], now), sg.no.abbreviate(e['mort']['texte'].split(' : ')[0], abr)) if e['mort'] else ''))
    elif r['membre']:
        out.append(r['membre'])
    elif e['lo'] is not None:
        rng = fourchette
        pct = lambda x: ' (%s%%)' % rng(100 * x['lo'] // m[1], min(100, -(-100 * x['hi'] // m[0])) if m[0] else 100) if m and m[1] != math.inf else ''
        out.append('**%s**%s PV' % (rng(e['lo'], e['hi']), '/' + rng(*m) if m else '') + pct(e))
        x = r.get('possible')
        if x and (x['lo'], x['hi']) != (e['lo'], e['hi']):
            out.append('Si réactivé : **%s** PV' % rng(x['lo'], x['hi']) + pct(x))
        if r.get('estimation'):
            lo, hi, m0, m1, n = r['estimation']
            out.append('Bestiaire : ~%s/%s PV (%d monstre%s)' % (rng(lo, hi), rng(m0, m1), n, 's' if n > 1 else ''))
        if e.get('prochaine'):
            p0, p1 = e['prochaine']
            out.append(('DLA %s | Réactivation possible depuis %s-%s (%s), non confirmée' if x else 'DLA %s | Prochaine %s-%s (%s)') % ('supposée %s-%s' % tuple(heure(t, now) for t in e['supposee']) if e.get('supposee') else heure(e['derniere'], now), heure(p0, now), heure(p1, now), rng(*r['tour']) + 'h'))
            if e.get('gain') and r['reg'] and not x:
                a, b = e['gain']
                apres = tuple(min(v, m[1]) if m else v for v in (e['lo'] + a, e['hi'] + b))
                out.append('Réactivation : %s PV (+%s PV%s)' % (rng(*apres), rng(a, b), ', REG %+d' % -e['malus'] if e['malus'] else ''))
    else:
        out.append('PV restants inconnus : ni PV max, ni CdM ou AA.')
    return out


def etat_court(r):
    """{'blessure': (min, max) en % ou None, 'pv': « 143-163/260-280 »} d'un bilan, None si mort ou sans PV connus"""
    e, m = r['etat'], r['pv_max'] if r['pv_max'] and None not in r['pv_max'] else None
    if e['mort'] or r['mort'] or e['lo'] is None or not m:
        return None
    pleine = (e['lo'], e['hi']) == tuple(m)
    pct = (0, 0) if pleine else None if m[1] == math.inf or not m[0] else (100 - min(100, -(-100 * e['hi'] // m[0])), 100 - 100 * e['lo'] // m[1])
    return {'blessure': pct, 'pv': fourchette(*m) if pleine else fourchette(e['lo'], e['hi']) + '/' + fourchette(*m)}


SUIVIS_MAX = 60   # shortcut: 40 ms par monstre ; au-delà, seulement les derniers touchés, à calculer d'un seul coup si une vue en compte plus

def blesses(hook, ids):
    """{id: etat_court} des monstres de cette liste que la coterie a frappés ou examinés ces derniers jours"""
    from sqlalchemy import text as sql_text
    import modules.globals as sg
    membres = hook.coterie.members_list_sharing(None, None, True, True)
    if not ids or not membres:
        return {}
    suivis = sg.db.session.execute(sql_text(
        'with m as materialized (select id, time from event where owner_id = any(:o) and time >= :t) '
        'select b, max(time) from (select x.def_id b, m.time from m join event_battle x on x.id = m.id where x.def_id = any(:i) '
        'union all select x.mob_id, m.time from m join event_cdm x on x.id = m.id where x.mob_id = any(:i)) q group by b order by 2 desc limit :n'),
        {'o': membres, 't': datetime.datetime.now() - datetime.timedelta(days=JOURS), 'i': list(ids), 'n': SUIVIS_MAX}).fetchall()
    bilans = {i: bilan_pv(hook, i, bestiaire=False) for i, _ in suivis}
    return {i: c for i, c in ((i, r and etat_court(r)) for i, r in bilans.items()) if c}


if __name__ == '__main__':
    T = lambda h, m=0: datetime.datetime(2026, 12, 18, 0, 0) + datetime.timedelta(hours=h, minutes=m)
    assert blessure_vie(90, 350, 370) == (17, 52) and blessure_vie(0, 350, 370) == (350, 370)
    bil = lambda lo, hi, m, mort=None: etat_court({'etat': {'lo': lo, 'hi': hi, 'mort': mort}, 'mort': False, 'pv_max': m})
    assert bil(143, 163, (260, 280)) == {'blessure': (37, 49), 'pv': '143-163/260-280'} and bil(330, 350, (330, 350)) == {'blessure': (0, 0), 'pv': '330-350'}
    assert bil(115, math.inf, (200, math.inf)) == {'blessure': None, 'pv': '>115/>200'} and bil(0, 0, (260, 280), True) is None and bil(None, None, None) is None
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
    assert (e['lo'], e['hi']) == (27, 49), e
    assert 54 >= e['hi'] and e['derniere'] == T(24, 53) and e['malus'] == 59 and e['prochaine'][0] == T(31, 53), e
    assert [l for _, l in lignes] == ['Rafale : -34 (REG -32 ×2) => 316-336', 'Vampirisme : -121 => 195-215', 'PM : -123 => 72-92', 'PM : -9 => 63-83',
                                      'Rafale : -36 (REG -27 ×2) => 27-47', 'Réactivé (Mortification sur Cageux) : +0-1 (REG -59) => 27-48',
                                      'CdM => 27-49'], lignes   # avant la première blessure : rien ; 04h44 sans « joue » : même tour ; CdM 7 h après : réactivation non vue possible
    assert e['gain'] == (0, 1), e
    # Le Vampire 8152410 du 31/12 (tour de 12 à 14 h) : joué à 05h51 puis à 10h06, deux tours ; un déplacement ou un trõll garde l'ancienne règle
    vamp = lambda **k: [{'t': T(1), 'texte': 'x', 'genre': 'coup', 'pdv': 100}] + [{'t': T(*h), 'texte': 'AA', 'genre': 'activite', **k} for h in ((5, 51), (10, 6), (10, 7))]
    lignes, e = estime(vamp(joue=True), (180, 200), (15, 15), (12, 14), T(11))
    assert [t for t, _ in lignes] == [T(1), T(5, 51), T(10, 6)] and e['derniere'] == T(10, 6), lignes
    assert estime(vamp(), (180, 200), (15, 15), (12, 14), T(11))[1]['derniere'] == T(5, 51)
    # Coup non mortel qui mène à 0 : réactivation supposée si le temps la permet (ici 8 h après la première blessure, tour de 7 h), sinon rien
    coup = lambda h, p, **k: {'t': T(h), 'texte': 'x', 'genre': 'coup', 'pdv': p, **k}
    vue = {'t': T(3), 'texte': 'y', 'genre': 'activite'}
    lignes, e = estime([coup(2, 80), vue, coup(11, 41)], (100, 100), (10, 10), (7, 9), T(12))
    assert [l for _, l in lignes] == ['x : -80 => 20', 'Réactivé (y) : +10-30 => 30-50', 'x : -41 => 0-9'], lignes
    lignes, e = estime([coup(2, 90), vue, coup(11, 41)], (100, 100), (10, 10), (7, 9), T(12))
    assert [l for _, l in lignes][2:] == ['Réactivation supposée : +10-30 => 30-70', 'x : -41 => 0-29'] and e['supposee'] == (T(10), T(11)) and e['prochaine'] == (T(17), T(20)), (lignes, e)
    assert [l for _, l in estime([coup(2, 90), vue, coup(9, 41)], (100, 100), (10, 10), (7, 9), T(12))[0]][2:] == ['x : -41 => 0']   # 6 h après : impossible
    assert len(estime([coup(2, 90), vue, coup(11, 41, mort=True)], (100, 100), (10, 10), (7, 9), T(12))[0]) == 3   # morte : rien à supposer
    assert len(estime([coup(2, 90), vue, coup(11, 99)], (100, 100), (10, 10), (7, 9), T(12))[0]) == 3   # ne suffirait pas
    assert 'supposée ×2' in estime([coup(2, 99), coup(20, 35)], (100, 100), (10, 10), (7, 9), T(21))[0][1][1]
    # Réactivation possible, non vue : le Zombi 8151048 (tour de 8 à 9 h, réactivé à 06h23, frappé à 16h34 et 17h20)
    zombi = [{'t': T(6, 23), 'texte': 'y', 'genre': 'activite'}, {**coup(7, 85), 't': T(7, 45)}, {**coup(16, 48), 't': T(16, 34)}, {'t': T(17, 20), 'texte': 'LdP', **effets('Effet immédiat : PV : -16 D3')}]
    regl = ((190, 200), (6, 6), (8, 9))
    base, e = estime(zombi, *regl, T(17, 30))
    lp, x = si_reactive(zombi, e, *regl, T(17, 30))
    assert ajoute_possible(base, base, lp) == [
        (T(7, 45), 'x : -85 => 105-115'), ((T(14, 23), T(15, 23)), 'Réactivation possible, non confirmée : +6-18 => 111-133'),
        (T(16, 34), 'x : -48 => 57-67 (si réactivé 63-85)'), (T(17, 20), 'LdP : -16D3 (16-48) => 9-51 (si réactivé 15-69)')], ajoute_possible(base, base, lp)
    assert heure((T(14, 23), T(15, 23)), T(17)) == '14h23-15h23' and (x['lo'], x['hi']) == (15, 69)
    assert si_reactive(zombi[:2], estime(zombi[:2], *regl, T(12))[1], *regl, T(12)) is None   # trop tôt
    lp, x = si_reactive(zombi[:2], e, *regl, T(23))   # deux tours possibles sans rien entre eux : une seule ligne
    assert lp[-1][1] == 'Réactivations possibles ×2, non confirmées : +6-36 => 111-151', lp
    # Le Mohrg 7880184 du 01/01 : la CdM compte déjà les réactivations non vues avant elle, « si réactivé » ne vient qu'après
    mohrg = [{'t': T(0), 'texte': 'CdM', 'genre': 'blessure', 'b': 0}, {'t': T(1), 'texte': 'y', 'genre': 'activite'}, coup(9, 123), {'t': T(10, 3), 'texte': 'CdM', 'genre': 'blessure', 'b': 30, 'pdv': (400, 420)}, coup(11, 33)]
    regl = ((400, 410), (25, 25), (6, 7))
    base, e = estime(mohrg, *regl, T(12))
    assert [l for _, l in base] == ['x : -123 => 277-287', 'CdM => 277-311', 'x : -33 => 244-278'] and e['mesure'] == T(10, 3), base
    lp, x = si_reactive(mohrg, e, *regl, T(12))
    assert [(t, l) for t, l in ajoute_possible(base, base, lp)][1:3] == [(T(10, 3), 'CdM => 277-311'), ((T(10, 3), T(10, 3)), 'Réactivation possible, non confirmée : +25-75 => 302-386')], lp
    assert heure((T(10, 3), T(10, 3)), T(12)) == 'dès 10h03'
    assert estime(mohrg[:1] + [coup(2, 123)] + mohrg[3:4], *regl, T(12))[0][-1][1] == 'CdM => 277-287'   # aucune activité vue : rien de plus à supposer
    # Valeur exacte (trõll membre) et soin plafonné au maximum
    lignes, e = estime([{'t': T(1), 'texte': 'x', 'genre': 'coup', 'pdv': 11, 'v': 188}, {'t': T(2), 'texte': 's', 'genre': 'soin', 'pdv': 80}], (235, 235), None, None, T(3))
    assert (e['lo'], e['hi']) == (235, 235) and lignes[0][1] == 'x : -11 => 188', lignes
    # « PV supérieurs à 200 » (CdM de niveau 1) : un minimum, jamais une valeur exacte ; une CdM plus précise reprend la main
    assert paire_pv((200, None)) == (200, math.inf) and paire_pv((None, 50)) == (0, 50) and paire_pv((None, None)) is None
    coups = [{'t': T(1 + i), 'texte': 'x', 'genre': 'coup', 'pdv': p} for i, p in enumerate((85, 34, 34, 62, 78))]
    lignes, e = estime(coups, (200, math.inf), None, None, T(9))
    assert [l for _, l in lignes] == ['x : -85 => >115', 'x : -34 => >81', 'x : -34 => >47', 'x : -62 => >0', 'x : -78 => >0'], lignes
    lignes, e = estime(coups + [{'t': T(8), 'texte': 'CdM', 'genre': 'blessure', 'b': 95, 'pdv': (370, 390)}], (200, math.inf), None, None, T(9))
    assert (e['lo'], e['hi']) == (0, 36), e
    # Avec les PV du bestiaire à côté
    a, b = estime(coups, (200, math.inf), None, None, T(9))[0], estime(coups, (200, 370), None, None, T(9))[0]
    assert [l for _, l in ajoute_bestiaire(a, b)][::4] == ['x : -85 => >115 (~115-285)', 'x : -78 => >0 (~0-77)'], ajoute_bestiaire(a, b)
    # Sans PV max ni CdM : seulement les dégâts
    lignes, e = estime([{'t': T(1), 'texte': 'x', 'genre': 'coup', 'pdv': 5}], None, None, None, T(2))
    assert e['lo'] is None and lignes[0][1] == 'x : -5'
    # Potion lancée : le mail ne donne que les dés (Zombi 8151048, 16D3 après 57-67 PV)
    assert effets('Effet immédiat : PV : -16 D3') == {'pdv': 16, 'max': 48, 'des': '16D3', 'genre': 'coup'} and effets('PV : -22')['max'] == 22 and effets(None) == {}
    assert effets('DEG : +5 | REG : +6 | Durée : 4 tours | Effet immédiat : PV : +10 D3') == {'pdv': 10, 'max': 30, 'des': '10D3', 'genre': 'soin', 'malus': [(-6, 4)]}
    assert effets('Régénération : -1 | PV : -7', 1) == {'note': 'PV -7 par tour ×1', 'malus': [(1, 1)]} and effets('PV : -1D3', 2) == {'note': 'PV -1D3 par tour ×2'}
    # Potion lancée puis runes : malus et bonus de régénération pris à la réactivation
    lignes, e = estime([coup(1, 60), {'t': T(2), 'texte': 'Rune', 'genre': 'coup', **effets('REG : -6 | Durée : 2 tours')}, {'t': T(3), 'texte': 'LdP', 'genre': 'coup', **effets('REG : +2 | Durée : 1 tours')},
                        {'t': T(4), 'texte': 'y', 'genre': 'activite'}], (100, 100), (10, 10), (7, 9), T(5))
    assert [l for _, l in lignes][1:] == ['Rune (REG -6 ×2)', 'LdP (REG +2)', 'Réactivé (y) : +6-26 (REG -4) => 46-66'] and e['malus'] == 6, lignes
    lignes, e = estime([coup(1, 133), {'t': T(2), 'texte': 'LdP', **effets('Effet immédiat : PV : -16 D3')}, {'t': T(3), 'texte': 'LdP', **effets('Effet immédiat : PV : +10 D3')}], (190, 200), None, None, T(4))
    assert [l for _, l in lignes][1:] == ['LdP : -16D3 (16-48) => 9-51', 'LdP : +10D3 (10-30) => 19-81'], lignes
    # Membre (sans durée de tour) : ses actions et les coups sans effet ne sont pas listés
    lignes, e = estime([{'t': T(1), 'texte': 'Charge', 'genre': 'activite'}, {'t': T(2), 'texte': 'Baroufle', 'genre': 'coup'}], (235, 235), None, None, T(3))
    assert lignes == [] and e['derniere'] is None, lignes
    # Déplacement vu entre deux positions
    fs = faits(1, [], [(T(1), (1, 2, -3)), (T(2), (1, 2, -3)), (T(5), (2, 2, -3))], T(0))
    assert [f['texte'] for f in fs] == ['Déplacé : 1/2/-3 → 2/2/-3'] and fs[0]['t'] == T(5), fs
    print('OK')
