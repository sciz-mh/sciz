#!/usr/bin/env python3
#coding: utf-8
#
# Carte 2D d'une coterie : ce que voient ses membres, les lieux du Hall et les pièges de la coterie.
# - trõlls, monstres, trésors, champignons : la vue des membres qui la partagent, depuis le début de leur partage ;
# - lieux (portails, tanières, trous…) : connus de SCIZ, publics pour tous les inscrits, sauf les pièges ;
# - destination et provenance d'un portail : seulement pour les portails créés par la coterie ;
# - pièges : seulement ceux posés par les membres de la coterie qui partagent leurs événements et leur vue.

# IMPORTS
from classes.being import Being
from classes.being_mob import Mob
from classes.champi import Champi
from classes.event_cp import cpEvent
from classes.champi_private import ChampiPrivate
from classes.lieu import Lieu
from classes.lieu_piege import Piege
from classes.lieu_portail import Portail
from classes.tresor import Tresor
from classes.tresor_private import TresorPrivate
from modules import diplomatie
from modules.mob_lookup import mob_fiche
from modules.troll_lookup import coterie_sharers, share_starts, troll_fiche
from sqlalchemy import func, text
import datetime, re, time
import modules.globals as sg

JOURS = (1, 7, 30)
VIE_PORTAIL = datetime.timedelta(days=7)   # mesuré sur 3 ans de portails : aucun n'est revu plus de 7 jours après sa création, sauf une panne du jeu
BORD = 120   # au-delà : arènes et autres lieux hors du Hall
# Genre (table, colonne d'identifiant)
VUS = {'trolls': ('being_troll_private', 'troll_id'), 'monstres': ('being_mob_private', 'mob_id'),
       'tresors': ('tresor_private', 'tresor_id'), 'champignons': ('champi_private', 'champi_id')}
SUIVANT = re.compile(r'apprivois|^familier\b|nâ-hàniym|^gowap express', re.I)
# Gabarits de MountyHall, devant ou derrière le nom de l'espèce. « Géant » n'y est pas : Rat Géant est une espèce
GABARIT_AVANT = re.compile(r"""^(?:(?:Gros(?:se)?|Petite?|Grande?|Enorme|Héros|Shaman|Barbare|Scout|Sorci(?:er|ère)|Frondeu(?:r|se)|Voleu(?:r|se)|Guerri(?:er|ère)|Paysan(?:ne)?|Champion(?:ne)?
    |Archiatre|Prince(?:sse)?|Gardien(?:ne)?|Maître(?:sse)?|Reine|Alpha)\s+)+(?=\S)""", re.X)
GABARIT_APRES = re.compile(r"""(?:\s+(?:Coriace|Cogneu(?:r|se)|Ronfleu(?:r|se)|Corrompue?|Malade|Trappeu(?:r|se)|Poisseu(?:x|se)|Alchimiste|Fouisseu(?:r|se)|Frénétique|Floue?|Esculape|Traqueu(?:r|se)|Gargantuesque
    |Gigantesque|Colossale?|Effrayée?|Fou|Folle|Berserkere?|Guérisseu(?:r|se)|Fustigat(?:eur|rice)|Mutante?|Agressi(?:f|ve)|Cracheu(?:r|se)|Archaïque|Homomorphe|Homochrome|Psychophage
    |Fanatique|Médicastre|Implacable|Morticole|Invocat(?:eur|rice)|Soldat|Planquée?|Ethérée?|Mentat|Lobotomisat(?:eur|rice)|Nécromante?|Vorace|Enragée?|Ouvri(?:er|ère)|Attentionnée?
    |Spectrale?|Stridente?|Affamée?|Enflammée?|Réacti(?:f|ve)|Blindée?|Brutale?|Traff?iquée?|de\ \w+\ Cercle|des\ Abysses))+$""", re.X)
# Repaires : les lieux où la moitié au moins des monstres présents sont des nouveau-nés (10 à 20 % ailleurs), mesuré sur 28 000 monstres
# Un Gouffre n'est pas dangereux, malgré son nom
GENRES_LIEUX = (('danger', re.compile(r'^(Puits|Geyser|Fissure|Fosse)\b')),
                ('repaire', re.compile(r"^(Nid|Couvoir|Cocon|Terrier)\b|^(Portail Démoniaque|Porte d'Outre-Monde|Nexus |Pentacle d'Invocation)")),
                ('transport', re.compile(r'^(Portail|Sortie de Portail|Téléporteur)\b')))


_cache = {}

def _garde(cle, duree, calcul):
    """Résultat gardé en mémoire `duree` secondes (par processus) : le même pour tous les inscrits"""
    if cle not in _cache or _cache[cle][0] < time.time():
        for k, (fin, _) in list(_cache.items()):   # les périmés s'en vont : une clé par vue de joueur
            if fin < time.time():
                _cache.pop(k, None)
        _cache[cle] = (time.time() + duree, calcul())
    return _cache[cle][1]


def genre_lieu(nom):
    return next((g for g, motif in GENRES_LIEUX if motif.search(nom or '')), 'lieu')


def espece(nom, connues=()):
    """« Elémentaire Magmatique » pour « Prince Elémentaire Magmatique Cogneur » : sans gabarit, puis réduit à l'espèce du bestiaire si elle est connue"""
    entier = GABARIT_AVANT.sub('', nom.strip())
    if entier in connues:   # Petit Nécromant : Nécromant est ici l'espèce
        return entier
    nom = GABARIT_AVANT.sub('', GABARIT_APRES.sub('', nom.strip()))   # derrière d'abord : dans « Sorcière Floue », Sorcière est l'espèce
    return max((c for c in connues if c and re.search(r'(?<!\w)%s(?!\w)' % re.escape(c), nom)), key=len, default=nom)


def lieux():
    """Lieux vus depuis 30 jours, et toutes les gares : {'noms': […], 'genres': […], 'lieux': [[id, nom, genre, x, y, n]], 'trous': [[x, y, fond]]}"""
    def calcul():
        noms, genres, out, trous = {}, {}, [], {}
        for i, nom, x, y, n, tgv in sg.db.session.execute(text(
                "select id, nom, pos_x, pos_y, pos_n, tgv from sciz.lieu where destroyed is not true and type <> 'Piège' and nom not like 'Piège%' "
                "and (tgv or last_seen_at > now() - interval '30 days') and abs(pos_x) <= :b and abs(pos_y) <= :b and pos_n is not null"), {'b': BORD}):
            if (nom or '').startswith('Trou de Météorite'):   # 28 000 lieux, mais 306 puits verticaux qui partent tous de la surface
                trous[x, y] = min(n, trous.get((x, y), 0))
                continue
            nom = (nom or 'Lieu').strip()
            out.append((i, noms.setdefault(nom, len(noms)), genres.setdefault('transport' if tgv else genre_lieu(nom), len(genres)), x, y, n))
        return {'noms': list(noms), 'genres': list(genres), 'lieux': out, 'trous': [[x, y, n] for (x, y), n in trous.items()]}
    return _garde('lieux', 600, calcul)


def stations():
    """Gares de T.G.V. et leurs tarifs publics, relus chaque nuit (MhCaller.stations_ftp_call) : [[id, x, y, n, prix, facteur, nom]]"""
    return _garde('stations', 600, lambda: [[*r[:6], (r[6] or 'Station').strip()] for r in sg.db.session.execute(text(
        'select id, pos_x, pos_y, pos_n, tgv_prix, tgv_facteur, nom from sciz.lieu where tgv and destroyed is not true and pos_n is not null'))])


def niveaux():
    """(nom, âge) d'un monstre -> (niveau min, niveau max, famille), d'après toutes les CdM"""
    return _garde('niveaux', 86400, lambda: {(r[0], r[1]): tuple(r[2:]) for r in sg.db.session.execute(text(
        "select mob_nom, mob_age, percentile_disc(0.5) within group (order by niv_min) filter (where niv_min <= niv_max), "
        "percentile_disc(0.5) within group (order by niv_max) filter (where niv_min <= niv_max), "
        "mode() within group (order by btrim(mob_race, E' \\t')) from sciz.event_cdm where mob_nom is not null group by 1, 2"))})


def _appels(membres, starts):
    """{trõll: date de sa dernière vue relevée}, depuis le début de son partage"""
    return {v: t for v, t in sg.db.session.execute(text(
        "select user_id, max(time) from sciz.user_mh_call where user_id = any(:m) and nom = 'Vue2' and status = 0 group by 1"), {'m': list(membres)}) if starts.get(v) is None or t >= starts[v]}


def _suivants():
    return _garde('suivants', 600, lambda: {r[0] for r in sg.db.session.execute(text(
        # Saute d'un monstre au suivant dans l'index being_mob_private_suivants : à froid, tout lire prenait 4 s
        'with recursive m as (select min(mob_id) i from sciz.being_mob_private where owner_id is not null union all '
        'select (select min(mob_id) from sciz.being_mob_private where owner_id is not null and mob_id > m.i) from m where m.i is not null) '
        'select i from m where i is not null'))})


def _lignes(genre, membres, jours, dates=None, boite=None):
    """Positions vues par les membres eux-mêmes (à ces dates seulement) : [(id, observateur, x, y, n, date, vient d'un appel de vue)]
    boite (x, y, r) : seulement ce qui a été vu au moins une fois là, avec toutes ses positions pour garder la dernière"""
    table, cle = VUS[genre]
    par = {'m': list(membres), 'j': jours, **({} if dates is None else {'d': list(dates)})}
    if boite is not None and membres:   # en deux requêtes : réunies, Postgres choisit un plan dix fois plus lent
        par['i'] = [r[0] for r in sg.db.session.execute(text(
            'select distinct %s from sciz.%s where viewer_id = any(:m) and last_seen_by = viewer_id and last_seen_at > now() - make_interval(days => :j) '
            'and pos_x between :x - :r and :x + :r and pos_y between :y - :r and :y + :r' % (cle, table)), {**par, **dict(zip('xyr', boite))})]
    return sg.db.session.execute(text(
        "select %s, viewer_id, pos_x, pos_y, pos_n, last_seen_at, last_seen_with = 'SV2' from sciz.%s where viewer_id = any(:m) and last_seen_by = viewer_id "
        'and last_seen_at > now() - make_interval(days => :j) and pos_x is not null and pos_y is not null and pos_n is not null%s' % (cle, table, ('' if dates is None else ' and last_seen_at = any(cast(:d as timestamp[]))') + ('' if boite is None else ' and %s = any(:i)' % cle))),
        par).fetchall() if membres else []


def zones_vues(membres, appels, lignes):
    """[(date, xmin, xmax, ymin, ymax, nmin, nmax)] : la zone de la dernière vraie vue de chaque membre. Déduite de ce qu'elle montre
    (boîte entourant ses éléments, dans `lignes` : {genre: positions}), donc jamais plus grande que la vraie. L'heure vient de l'appel : une fiche
    recopiée d'un autre membre garde sa mention SV2 avec une autre date, et passerait pour une vue presque vide.
    Les suivants ne comptent pas : leur position peut venir d'un autre membre sans que la date change. Une boîte plus large que la vue du trõll est écartée."""
    portee = dict(sg.db.session.execute(text(
        'select troll_id, coalesce(base_vue_max, base_vue_min) + coalesce(bonus_vue_phy, 0) + coalesce(bonus_vue_mag, 0) from sciz.being_troll_private '
        'where troll_id = viewer_id and troll_id = any(:m)'), {'m': list(membres)}).fetchall())
    boites, suivants = {}, _suivants()
    for genre, rows in lignes.items():
        for i, v, x, y, n, t, sv2 in rows:
            if sv2 and appels.get(v) == t and not (genre == 'monstres' and i in suivants):
                b = boites.get(v)
                if b is None:
                    boites[v] = [x, x, y, y, n, n]
                else:
                    b[0], b[1], b[2], b[3], b[4], b[5] = min(b[0], x), max(b[1], x), min(b[2], y), max(b[3], y), min(b[4], n), max(b[5], n)
    return [(appels[v], *b) for v, b in boites.items() if portee.get(v) is not None and max(b[1] - b[0], b[3] - b[2]) <= 2 * (portee[v] + 2)]   # + 2 : un bonus de vue a pu changer


def dernieres(rows, starts, zones):
    """{id: (date, x, y, n, [observateurs possibles, à cette date], fantôme)} : la dernière position vue par un membre.
    Fantôme : une vue plus récente d'un membre couvre cette case sans le montrer (parti, ou caché)."""
    vus = {}
    for i, v, x, y, n, t, *_ in rows:
        if starts.get(v) is not None and t < starts[v]:
            continue
        if i not in vus or t > vus[i][0]:
            vus[i] = (t, x, y, n, [v])
        elif t == vus[i][0]:
            vus[i][4].append(v)
    return {i: p + (any(z[0] > p[0] and z[1] <= p[1] <= z[2] and z[3] <= p[2] <= z[4] and z[5] <= p[3] <= z[6] for z in zones),) for i, p in vus.items()}


def _ont_vu(paires):
    """Parmi ces (trõll, date), ceux qui ont vraiment un appel ou un mail à cette date : une position recopiée d'un autre
    membre garde le nom de l'ancien observateur"""
    if not paires:
        return set()
    qui, quand = zip(*paires)
    return {tuple(r) for r in sg.db.session.execute(text(
        'with p as (select * from unnest(cast(:q as integer[]), cast(:t as timestamp[])) as p(v, t)) '
        'select v, t from p where exists (select 1 from sciz.user_mh_call c where c.user_id = p.v and c.time = p.t) '
        'or exists (select 1 from sciz.event e where e.owner_id = p.v and e.time = p.t)'), {'q': list(qui), 't': list(quand)})}


# Fusionnent (Elémentaire Magmatique) ou disparaissent (Familier) sans jamais être déclarés morts : 8 à 26 % de morts connus parmi
# les disparus, contre 64 % en moyenne. Plus visibles là où on les a vus, ils n'y sont plus : ni fantômes, ni invisibles.
SANS_MORT = re.compile(r'\bMagmatique\b|\bFamilier\b')


def _vus(rows, starts, zones, fantomes=False):
    """Dernières positions ; fantomes : aussi ce qui n'est plus visible là où on l'a vu"""
    return {i: p for i, p in dernieres(rows, starts, zones).items() if fantomes or not p[5]}


def _details(sql, ids, **params):
    return {r[0]: r[1:] for r in sg.db.session.execute(text(sql), {'i': list(ids), **params})} if ids else {}


def carte(coterie, user_id, jours=7, pres=None):
    """Tout ce qui se place sur la carte de la coterie ; `vu` est en minutes depuis l'observation
    pres (x, y, r) : les alentours d'abord, x et y à None pour ceux du trõll qui regarde. Les fantômes n'y sont qu'approchés : la carte entière suit."""
    if pres and None in pres:
        ici = sg.db.session.execute(text('select pos_x, pos_y from sciz.being_troll_private where troll_id = :u and viewer_id = :u and pos_x is not null'), {'u': int(user_id)}).first()
        pres = (*ici, pres[2]) if ici else (0, 0, pres[2])
    profil, events, vue = coterie_sharers(coterie)
    # Toutes coteries confondues (administrateur, id 0), personne n'est « de la coterie »
    membres, starts, now = set(share_starts(coterie)) if coterie.id else set(), share_starts(coterie), datetime.datetime.now()
    # De minute à minute : l'écran retrouve l'heure exacte (« 11h26 ») à partir de `heure`
    min_ = lambda t: max(0, int((now.replace(second=0, microsecond=0) - t.replace(second=0, microsecond=0)).total_seconds() // 60))
    out = {'heure': now.isoformat(timespec='seconds'), 'jours': jours, 'partagent': len(vue), 'partiel': pres is not None}

    lignes = {g: _lignes(g, vue, jours, boite=pres) for g in VUS}
    zones = zones_vues(vue, _appels(vue, starts), lignes)
    trolls = _vus(lignes['trolls'], starts, zones, True)
    # Un membre qui partage son profil sans sa vue : sa propre position seulement. Celui qui regarde se voit toujours, lui seul
    for i, t, x, y, n in sg.db.session.execute(text(
            'select troll_id, last_seen_at, pos_x, pos_y, pos_n from sciz.being_troll_private where troll_id = viewer_id and troll_id = any(:m) and pos_x is not null '
            'and pos_n is not null and (troll_id = :u or last_seen_at > now() - make_interval(days => :j))'), {'m': list(profil | vue | {int(user_id)}), 'j': jours, 'u': int(user_id)}):
        if i == int(user_id):
            out['moi'] = {'x': x, 'y': y, 'n': n}
        if (i not in trolls or t >= trolls[i][0]) and (i == int(user_id) or (i in profil | vue and (starts.get(i) is None or t >= starts[i]))):
            trolls[i] = (t, x, y, n, [i] + (trolls[i][4] if i in trolls and trolls[i][0] == t else []), False)
    d = _details('select b.id, b.nom, t.race, t.niv, g.nom, t.guilde_id from sciz.being b join sciz.being_troll t on t.id = b.id left join sciz.guilde g on g.id = t.guilde_id where b.id = any(:i)', trolls)
    out['trolls'] = [{'id': i, 'nom': d[i][0] or 'Trõll %s' % i, 'race': d[i][1], 'niv': d[i][2], 'guilde': d[i][3], 'guilde_id': d[i][4], 'membre': i in membres,
                      'x': x, 'y': y, 'n': n, 'vu': min_(t), 'fantome': f} for i, (t, x, y, n, _, f) in trolls.items() if i in d]

    mobs = _vus(lignes['monstres'], starts, zones, True)
    d = _details('select b.id, b.nom, m.age, m.tag from sciz.being b join sciz.being_mob m on m.id = b.id where b.id = any(:i) and m.mort is not true', mobs)
    # Niveau des CdM faites par les membres, sinon celui du bestiaire pour ce nom et cet âge ; propriétaire d'un suivant
    cdm = _details('select c.mob_id, max(c.niv_min), min(c.niv_max) from sciz.event_cdm c join sciz.event e on e.id = c.id where c.mob_id = any(:i) and e.owner_id = any(:e) group by 1', mobs, e=list(events))
    suivis = _details('select distinct mob_id from sciz.being_mob_private where mob_id = any(:i) and viewer_id = any(:m) and owner_id = any(:e)', mobs, m=list(events | vue), e=list(events))
    nivs, vide = niveaux(), (None, None, None)
    out['monstres'] = []
    for i, (t, x, y, n, _, f) in mobs.items():
        if i not in d:
            continue
        nom, age, tag = d[i]
        if f and SANS_MORT.search(nom or ''):
            continue
        lo, hi, famille = nivs.get((nom, age), vide)
        c = cdm.get(i, vide)
        if c[0] is not None and c[1] is not None and c[0] <= c[1]:
            lo, hi = c[:2]
        out['monstres'].append({'id': i, 'nom': nom, 'age': age, 'tag': tag or None, 'niv': None if lo is None else [lo, hi],
                                'famille': famille, 'suivant': i in suivis or bool(SUIVANT.search(nom or '')), 'x': x, 'y': y, 'n': n, 'vu': min_(t), 'fantome': f})

    tresors = _vus(lignes['tresors'], starts, zones)
    d = _details('select id, type from sciz.tresor where id = any(:i) and destroyed is not true', tresors)
    noms = dict(sg.db.session.query(TresorPrivate.tresor_id, func.max(TresorPrivate.nom)).filter(TresorPrivate.tresor_id.in_(list(d)), TresorPrivate.nom != None,
                TresorPrivate.viewer_id.in_(list(events)), TresorPrivate.appris()).group_by(TresorPrivate.tresor_id)) if d and events else {}
    out['tresors'] = [{'id': i, 'nom': noms.get(i) or d[i][0] or 'Trésor', 'type': d[i][0], 'x': x, 'y': y, 'n': n, 'vu': min_(t)}
                      for i, (t, x, y, n, *_) in tresors.items() if i in d]

    champis = _vus(lignes['champignons'], starts, zones)
    d = _details('select id from sciz.champi where id = any(:i) and destroyed is not true', champis)
    out['champignons'] = [{'id': i, 'nom': 'Champignon', 'x': x, 'y': y, 'n': n, 'vu': min_(t)} for i, (t, x, y, n, *_) in champis.items() if i in d]

    # Qui a vu chaque élément : « par », et son nom dans « noms »
    vus = {'trolls': trolls, 'monstres': mobs, 'tresors': tresors, 'champignons': champis}
    surs = _ont_vu({(v, p[0]) for d in vus.values() for p in d.values() for v in p[4]})
    for genre, d in vus.items():
        for e in out[genre]:
            t, *_, qui, _ = d[e['id']]
            e['par'] = next((v for v in qui if (v, t) in surs), None)
    out['noms'] = dict(sg.db.session.query(Being.id, Being.nom).filter(Being.id.in_({v for v, _ in surs})).all())

    # Portails de la coterie et leur sortie, pour les relier sur la carte : [[x, y, n, xd, yd, nd]]
    out['liens'] = [[p['x'], p['y'], p['n'], p['xd'], p['yd'], p['nd'], p['id']] for p in portails(coterie) if p['sur']]
    out['pieges'] = [{'id': p['id'], 'nom': p['nom'], 'x': p['x'], 'y': p['y'], 'n': p['n'], 'coterie': p['coterie']} for p in _pieges(coterie, vue)]
    out['diplomatie'], out['statuts'], out['admin'] = diplomatie.liste(coterie.id), diplomatie.statuts(coterie.id), coterie.has_partage(user_id, True)
    out['chasse'] = coterie.grouped and out['admin']   # peut lancer un écho de chasse, y compris depuis le jeu
    return out


# CARTE COMMUNAUTAIRE : pour tout inscrit. Rien de ce que sait une coterie n'en sort : ni trõll, ni piège, ni trésor, ni portail de
# téléportation, ni qui a vu un monstre, ni son nom donné par un joueur, ni ses CdM. Les monstres qui ont un propriétaire n'y sont pas.

PORTAIL = re.compile(r'^(Portail(?! Démoniaque)|Sortie de Portail)\b')   # même règle dans lib/carte.js


def _monstres_communs():
    """Monstres vus depuis 30 jours par ceux qui partagent leur vue avec au moins un groupe : [(jours depuis la vue, monstre)]"""
    starts = {u: None if sans else debut for u, sans, debut in sg.db.session.execute(text(
        'select p.user_id, bool_or(p.start is null), min(p.start) from sciz.user_partage p join sciz.coterie c on c.id = p.coterie_id where c.grouped and p."sharingView" '
        'and p.pending is not true and (p.start is null or p.start < now()) and (p."end" is null or p."end" > now()) group by 1'))}
    appels = _appels(starts, starts)
    lignes = {g: _lignes(g, starts, 30, None if g == 'monstres' else appels.values()) for g in VUS}   # les autres genres ne servent qu'à délimiter les vues
    mobs, now, nivs = _vus(lignes['monstres'], starts, zones_vues(starts, appels, lignes)), datetime.datetime.now(), niveaux()
    d = _details('select b.id, b.nom, m.age from sciz.being b join sciz.being_mob m on m.id = b.id where b.id = any(:i) and m.mort is not true', mobs.keys() - _suivants())
    out = []
    for i, (t, x, y, n, *_) in mobs.items():
        if i in d and not SUIVANT.search(d[i][0] or ''):
            lo, hi, famille = nivs.get(d[i], (None, None, None))
            # Au jour près : une heure exacte trahirait le passage d'un trõll
            out.append((max(0, (now - t).days), {'id': i, 'nom': d[i][0], 'age': d[i][1], 'niv': None if lo is None else [lo, hi], 'famille': famille, 'x': x, 'y': y, 'n': n}))
    return now, out


def communautaire(user_id, jours=7):
    """Même forme que carte(), avec les seuls monstres. `moi` est la position de celui qui demande, pour centrer sa carte"""
    now, monstres = _garde('monstres', 1800, _monstres_communs)
    moi = sg.db.session.execute(text('select pos_x, pos_y, pos_n from sciz.being_troll_private where troll_id = :u and viewer_id = :u and pos_x is not null and pos_n is not null'), {'u': int(user_id)}).first()
    return {'heure': now.isoformat(timespec='seconds'), 'jours': jours, 'trolls': [], 'tresors': [], 'champignons': [], 'pieges': [], 'diplomatie': [], 'admin': False,
            'monstres': [{**m, 'vu': j * 1440} for j, m in monstres if j < jours], **({'moi': dict(zip('xyn', moi))} if moi else {})}


def fiche_communautaire(genre, id_):
    if genre == 'monstres':
        m = next((m for _, m in _garde('monstres', 1800, _monstres_communs)[1] if m['id'] == id_), None)
        if m is None:
            return None
        mob = sg.db.session.get(Mob, id_)
        return _fiche('%s%s (%s)' % (m['nom'], ' [%s]' % m['age'] if m['age'] else '', id_), [('Famille', m['famille']), ('Niveau', m['niv'] and fourchette(m['niv']))],
                      mob.link, mob.blason_uri if (mob.blason_uri or '').startswith('http') else None)
    if genre == 'lieux':
        p = sg.db.session.get(Lieu, id_)
        return None if p is None or PORTAIL.search((p.nom or '').strip()) else fiche(None, 'lieux', id_)
    return None


def portails(coterie):
    """Portails encore ouverts créés par la coterie, avec leur destination. Celle des autres ne doit JAMAIS sortir d'ici : ils ne sont pour eux que des lieux.
    « sur » : la sortie qu'on voit à la destination vient bien de ce portail ; « sortie » : son numéro, si SCIZ l'a déjà vue"""
    createurs = coterie.members_list_sharing(True, None, True)
    if not createurs:
        return []
    depuis = datetime.datetime.now() - VIE_PORTAIL
    rows = sg.db.session.query(Portail, Being.nom).outerjoin(Being, Being.id == Portail.owner_id).filter(
        Lieu.owner_id.in_(createurs), Lieu.destroyed.isnot(True), Portail.creation_datetime > depuis, Lieu.pos_n.isnot(None)).all()
    if not rows:
        return []
    fins = {(p.pos_x_dst, p.pos_y_dst, p.pos_n_dst) for p, _ in rows}
    xs = [f[0] for f in fins]
    rivaux = [r for r in sg.db.session.query(Portail.id, Portail.creation_datetime, Portail.pos_x_dst, Portail.pos_y_dst, Portail.pos_n_dst).filter(
        Portail.creation_datetime > depuis, Portail.pos_x_dst.in_(xs)) if tuple(r[2:]) in fins]
    sorties = [r for r in sg.db.session.query(Lieu.id, Lieu.last_seen_at, Lieu.pos_x, Lieu.pos_y, Lieu.pos_n).filter(
        Lieu.nom == 'Sortie de Portail', Lieu.last_seen_at > depuis, Lieu.pos_x.in_(xs)) if tuple(r[2:]) in fins]
    res = []
    for p, nom in rows:
        sur, sortie = provenance(p.creation_datetime, (p.pos_x_dst, p.pos_y_dst, p.pos_n_dst), rivaux, sorties)
        res.append({'id': p.id, 'x': p.pos_x, 'y': p.pos_y, 'n': p.pos_n, 'xd': p.pos_x_dst, 'yd': p.pos_y_dst, 'nd': p.pos_n_dst, 'creation': p.creation_datetime,
                    'createur': '%s (%d)' % (nom, p.owner_id) if nom else None, 'sur': sur, 'sortie': sortie})
    return res


def provenance(creation, fin, rivaux, sorties):
    """(sûr, numéro de la sortie). Pas sûr si un portail plus récent, de n'importe qui, mène à la même case, ou si deux sorties y ont été vues depuis"""
    vues = {i for i, vu, *pos in sorties if tuple(pos) == fin and vu >= creation}
    # shortcut: un portail coupé puis remplacé par un trõll hors de SCIZ, sans que personne ait vu l'ancienne sortie, reste indétectable
    return not any(c > creation and tuple(pos) == fin for _, c, *pos in rivaux) and len(vues) < 2, min(vues) if len(vues) == 1 else None


def des_piege(vue, esq):
    """Dégâts d'un piège à feu, en D3 : (Vue + Esquive) / 2, caractéristiques de base (vérifié sur les mails : 15D3, 29 en moyenne)"""
    return None if vue is None or esq is None else (vue + esq) // 2


def texte_des(lo, hi):
    """« 7D3 (~14) », « 12-15D3 (~24-30) », ou « ≥17D3 » si seul le minimum est connu"""
    if not lo or not hi or lo > hi:
        return '≥%dD3' % lo if lo else None
    return '%dD3 (~%d)' % (lo, 2 * lo) if lo == hi else '%d-%dD3 (~%d-%d)' % (lo, hi, 2 * lo, 2 * hi)


def degats_pieges(coterie, ids):
    """{piège à feu de la coterie: dégâts en texte}. MountyHall les calcule à l'explosion, donc avec les caractéristiques actuelles du
    poseur : profil partagé de moins de 30 jours, sinon AA. À défaut, celles connues à la pose sont un minimum : elles ne font que monter.
    Rien si un suivant l'a posé : ses caractéristiques ne sont pas connues."""
    res, profils = {}, {}
    for e in sg.db.session.query(cpEvent).filter(cpEvent.piege_id.in_(ids), cpEvent.piege_type == 'Feu') if ids else []:
        if e.poseur:
            continue
        if e.owner_id not in profils:
            tp, _, _, sources = troll_fiche(coterie, e.owner_id, brut=True)
            sp4 = sources.get('sp4')
            connu = tp is not None and (sp4 is None or sp4 > datetime.datetime.now() - datetime.timedelta(days=30))
            profils[e.owner_id] = (des_piege(tp.base_vue_min, tp.base_esq_min), des_piege(tp.base_vue_max, tp.base_esq_max)) if connu else (None, None)
        lo, hi = profils[e.owner_id]
        texte = texte_des(lo, hi) or texte_des(e.deg_min, None)
        if texte:
            res[e.piege_id] = texte
    return res


def _pieges(coterie, vue):
    """Pièges posés par la coterie (coterie: True), et ceux que ses membres ont vus depuis 30 jours sans les avoir posés.
    D'un piège qui n'est pas à elle, la coterie ne sait que ce qu'elle a vu : ni poseur, ni MM, ni date."""
    poseurs = coterie.members_list_sharing(True, None, True)
    if not poseurs and not vue:
        return []
    rows = sg.db.session.execute(text(
        "select l.id, l.nom, l.pos_x, l.pos_y, l.pos_n, l.owner_id = any(:p), p.piege_type, p.piege_mm, p.creation_datetime, b.nom, l.owner_id, v.nom, l.last_seen_by, l.last_seen_at from sciz.lieu l "
        "left join sciz.lieu_piege p on p.id = l.id left join sciz.being b on b.id = l.owner_id left join sciz.being v on v.id = l.last_seen_by "
        "where (l.type = 'Piège' or l.nom like 'Piège%%') and l.destroyed is not true and l.pos_x is not null and l.pos_n is not null "
        "and (l.owner_id = any(:p) or (l.last_seen_by = any(:v) and l.last_seen_at > now() - interval '30 days'))"), {'p': list(poseurs), 'v': list(vue)})
    out = []
    for i, nom, x, y, n, sien, t, mm, quand, poseur, pid, vu_par, vu_id, vu_le in rows:
        sien = bool(sien)
        out.append({'id': i, 'nom': ('Piège à ' + t) if t else (nom or 'Piège').strip(), 'x': x, 'y': y, 'n': n, 'coterie': sien,
                    'mm': mm if sien else None, 'creation': quand if sien else None, 'poseur': '%s (%s)' % (poseur, pid) if sien and pid else None,
                    'vu_par': None if sien else '%s (%s)' % (vu_par, vu_id), 'vu_le': None if sien else vu_le})
    return out


def pieges_vus(coterie, x, y, n, h, v):
    """Pour l'extension : pièges de la zone que la coterie a vus sans les avoir posés"""
    return [{'id': p['id'], 'nom': p['nom'], 'pos_x': p['x'], 'pos_y': p['y'], 'pos_n': p['n'], 'vu_par': p['vu_par'], 'vu_le': sg.format_time(p['vu_le'])}
            for p in _pieges(coterie, coterie_sharers(coterie)[2]) if not p['coterie'] and abs(p['x'] - x) <= h and abs(p['y'] - y) <= h and abs(p['n'] - n) <= v]


# FICHES

MOB_CHAMPS = (('Niveau', 'niv', ''), ('PV', 'pdv', ''), ('ATT', 'att', 'D6'), ('ESQ', 'esq', 'D6'), ('DEG', 'deg', 'D3'), ('REG', 'reg', 'D3'),
              ('ARM', 'arm', 'D3'), ('ARMP', 'arm_phy', ''), ('ARMM', 'arm_mag', ''), ('VUE', 'vue', ''), ('MM', 'mm', ''), ('RM', 'rm', ''))
MOB_DIVERS = (('Attaques par tour', 'nb_att_tour'), ('Vitesse', 'vit_dep'), ('Voit le caché', 'vlc'), ('Attaque à distance', 'att_dist'), ('Attaque magique', 'att_mag'), ('Vole', 'vole'))
# Lignes de la fiche texte d'un trõll reprises telles quelles
TROLL_CHAMPS = ('Race', 'Niveau', 'Guilde', 'Points de vie', 'PA', 'DLA', 'Fatigue', 'Concentration', 'PdV', 'Attaque', 'Esquive', 'Réflexe/Stabilité', 'Dégâts',
                'Régénération', 'Armure', 'Vue', 'Maîtrise Magique', 'Maitrise Magique', 'Résistance Magique', 'MM', 'RM')


def fourchette(v, unite=''):
    lo, hi = v
    if lo is None and hi is None:
        return None
    if lo is None or hi is None:
        return '%s%s %s' % (hi if lo is None else lo, unite, 'au plus' if lo is None else 'au moins')
    lo, hi = sorted((lo, hi))   # deux CdM peuvent se contredire
    return str(lo) + unite if lo == hi else '%s à %s%s' % (lo, hi, unite)


def _date(d):
    return d.strftime('%d/%m/%Y à %Hh%M') if d else None


def fiche(coterie, genre, id_):
    """{'titre', 'blason', 'lien', 'lignes': [[libellé, valeur]]}, ou None si la coterie ne le connaît pas"""
    profil, events, vue = coterie_sharers(coterie) if coterie else (set(), set(), set())   # sans coterie : un lieu de la carte communautaire
    membres = events | vue
    if genre == 'monstres':
        f = mob_fiche(coterie, id_)
        if f is None:
            return None
        m, l = f['mob'], []
        l.append(('Famille', (m.race or '').strip()))
        if f['blessure'] is not None:
            l.append(('Blessure', '%s%%' % f['blessure'] + (', vie ' + fourchette(f['vie']) if f['vie'] and fourchette(f['vie']) else '')))
        l += [(label, fourchette(f[a], unite)) for label, a, unite in MOB_CHAMPS]
        if f['aggro']:
            l.append(('Aggro', '%s, %s le %s' % (f['aggro'][2], f['aggro'][3], _date(f['aggro'][0]))))
        if f['capa_desc']:
            l.append(('Capacité', f['capa_desc'] + (' : ' + f['capa_effet'].strip() if f['capa_effet'] else '') + (', %s tours' % f['capa_tour'] if f['capa_tour'] else '')))
        l += [(k, 'oui' if f[a] is True else 'non' if f[a] is False else str(f[a])) for k, a in MOB_DIVERS if f[a] not in (None, '')]
        l.append(('Dernières infos', _date(f['maj'])))
        blason = m.blason_uri if (m.blason_uri or '').startswith('http') else None
        return _fiche(m.nom_complet, l, m.link, blason)
    if genre == 'trolls':
        texte, troll, _, sources = troll_fiche(coterie, id_)
        if troll is None:
            return None
        l = [tuple(p.strip() for p in ligne.split(' : ', 1)) for ligne in texte.split('\n')[1:] if ' : ' in ligne]
        l = [(k, v) for k, v in l if k in TROLL_CHAMPS]
        connus = dict(l)
        if 'Niveau' not in connus and troll.niv: l.insert(0, ('Niveau', str(troll.niv)))
        if 'Race' not in connus and troll.race: l.insert(0, ('Race', troll.race))
        if sources.get('sp4'): l.append(('Profil du', _date(sources['sp4'])))
        if sources.get('aa'): l.append(('Analyse Anatomique', '%s, par %s' % (_date(sources['aa'][0]), sources['aa'][1])))
        return _fiche(troll.nom_complet, l, troll.link, troll.blason_uri)
    if genre in ('tresors', 'champignons'):
        cls, cle, base = (TresorPrivate, 'tresor_id', Tresor) if genre == 'tresors' else (ChampiPrivate, 'champi_id', Champi)
        rows = sg.db.session.query(cls).filter(getattr(cls, cle) == id_, cls.viewer_id.in_(membres)).order_by(cls.last_seen_at.desc().nullslast()).all() if membres else []
        if not rows:
            return None
        siens = [r for r in rows if r.viewer_id in events and any(getattr(r, a, None) for a in ('last_event_update_at', 'stock_vu_at', 'emplacement'))]   # comme appris()
        v = lambda a: next((getattr(r, a) for r in siens if getattr(r, a) not in (None, '')), None)
        if genre == 'tresors':
            type_ = getattr(sg.db.session.get(base, id_), 'type', None)
            l = [('Type', type_), ('Effet', v('effet')), ('Poids', v('poids')), ('État', v('etat')), ('Mithril', 'oui' if v('mithril') else None)]
            nom = ' '.join(filter(None, (v('nom'), v('templates')))) or type_ or 'Trésor'
        else:
            l, nom = [('Qualité', v('qualite'))], v('nom') or 'Champignon'
        return _fiche('%s (%s)' % (nom, id_), l)
    if genre == 'pieges':
        p = next((p for p in _pieges(coterie, coterie_sharers(coterie)[2]) if p['id'] == id_), None)
        if p is None:
            return None
        return _fiche('%s (%s)' % (p['nom'], id_), [('Posé par', p['poseur'] if p['coterie'] else 'inconnu'), ('MM', p['mm'] and str(p['mm'])), ('Dégâts', degats_pieges(coterie, [id_]).get(id_) if p['coterie'] else None), ('Posé le', _date(p['creation']))])
    if genre == 'lieux' and id_ < 0:
        # Sortie pas encore vue d'un portail de la coterie : numéro du portail en négatif, la coterie seule la connaît
        sien = next((d for d in portails(coterie) if d['id'] == -id_ and d['sur']), None) if coterie else None
        if sien is None:
            return None
        return _fiche('Sortie de Portail (pas encore vue)', [('Origine', '%(x)s / %(y)s / %(n)s' % sien), ('Créé le', _date(sien['creation'])), ('Créé par', sien['createur'])])
    if genre == 'lieux':
        p = sg.db.session.get(Lieu, id_)
        if p is None or isinstance(p, Piege) or (p.nom or '').startswith('Piège'):
            return None
        l = []
        if p.type == 'Portail' and coterie:
            siens = portails(coterie)
            sien = next((d for d in siens if d['id'] == id_), None)
            if sien:
                l = [('Destination', '%(xd)s / %(yd)s / %(nd)s' % sien), ('Créé le', _date(sien['creation'])), ('Créé par', sien['createur'])]
            l += [('Origine', '%(x)s / %(y)s / %(n)s' % d) for d in siens if d['sur'] and d['sortie'] in (None, id_) and (d['xd'], d['yd'], d['nd']) == (p.pos_x, p.pos_y, p.pos_n)]
        if p.tgv:
            l.append(('Gare T.G.V.', 'fermée au public' if p.tgv_prix >= 20000 else 'prix public %s GG' % p.tgv_prix if p.tgv_prix else 'gratuite'))
        return _fiche('%s (%s)' % ((p.nom or 'Lieu').strip(), id_), l + [('Vu le', _date(p.last_seen_at))])
    return None


def vu_par(coterie, genre, id_, user_id):
    """{'quand': date exacte, 'par': « Nom (id) » ou None} de la dernière position connue de la coterie, None sans position"""
    if genre not in VUS:
        return None
    table, cle = VUS[genre]
    profil, _, vue = coterie_sharers(coterie)
    starts, soi = share_starts(coterie), {id_} & (profil | {int(user_id)}) if genre == 'trolls' else set()   # sa propre position : même règle que carte()
    rows = [(v, t) for v, t in sg.db.session.execute(text(
        'select viewer_id, last_seen_at from sciz.%s where %s = :i and viewer_id = any(:m) and last_seen_at is not null and pos_x is not null and pos_n is not null '
        'and (last_seen_by = viewer_id or viewer_id = any(:s))' % (table, cle)), {'i': id_, 'm': list(vue | soi), 's': list(soi)})
        if starts.get(v) is None or t >= starts[v] or v == int(user_id)]
    if not rows:
        return None
    quand = max(t for _, t in rows)
    qui = [v for v, t in rows if t == quand]
    par = next((v for v, _ in _ont_vu({(v, quand) for v in qui})), None)
    return {'quand': quand.isoformat(timespec='seconds'), 'par': '%s (%d)' % (sg.db.session.get(Being, par).nom, par) if par else None}


SOURCES = {'SV2': 'vue', 'SP4': 'profil', 'VL': 'Vision lointaine', 'IdT': 'IdT', 'CP': 'construction de piège', 'TP': 'téléportation'}


def _origine(i, par, avec, noms):
    """D'où vient une position : « Vue de Gérard », « Son profil », « Sa DLA »"""
    quoi = SOURCES.get(avec, avec or 'événement')
    if par == i:
        return {'SV2': 'Sa propre vue', 'SP4': 'Son profil', 'DLA': 'Sa DLA', 'Utilisateur': 'Sa DLA', 'Déplacement': 'Son déplacement'}.get(avec, 'Lui-même (%s)' % quoi)
    return '%s de %s' % (quoi[0].upper() + quoi[1:], '%s (%d)' % (noms[par], par) if noms.get(par) else par) if par else 'Inconnue'


def origines(positions, membres):
    """{id: (date, d'où vient la position)} pour [(id, date, observateur ou None, moyen, date du profil)]. Sans observateur noté,
    on cherche l'événement d'un membre à cette heure exacte."""
    cherche = {t for i, t, par, _, sp4 in positions if t and not par and t != sp4}
    mails = {}
    if cherche:
        for v, t, type_ in sg.db.session.execute(text(
                'select e.owner_id, e.time, e.sciz_type from unnest(cast(:m as integer[])) m(v) cross join unnest(cast(:t as timestamp[])) d(t) '
                'join sciz.event e on e.owner_id = m.v and e.time = d.t'), {'m': list(membres), 't': list(cherche)}):
            mails.setdefault(t, []).append((v, type_))
    trouve = {}
    for i, t, par, avec, sp4 in positions:
        if not par and t is not None:
            if t == sp4:
                par, avec = i, 'SP4'
            else:   # d'abord son propre mail
                par, avec = min(mails.get(t, ()), key=lambda e: e[0] != i, default=(None, None))
        trouve[i] = (t, par, avec)
    noms = dict(sg.db.session.query(Being.id, Being.nom).filter(Being.id.in_({p for _, p, _ in trouve.values() if p})).all())
    return {i: (t.strftime('%d/%m %Hh%M') if t else None, _origine(i, par, avec, noms)) for i, (t, par, avec) in trouve.items()}


def dans_zone(coterie, genre, x, y, n, h, v, jours=7):
    """Trõlls ou monstres dont la dernière position connue de la coterie est dans cette zone. À l'appelant d'écarter ceux qu'il voit."""
    table, cle = VUS[genre]
    vue, starts = coterie_sharers(coterie)[2], share_starts(coterie)
    if not vue:
        return []
    rows = sg.db.session.execute(text(
        'with ici as (select distinct %(c)s from sciz.%(t)s where viewer_id = any(:m) and last_seen_by = viewer_id and last_seen_at > now() - make_interval(days => :j) '
        'and pos_x between :x - :h and :x + :h and pos_y between :y - :h and :y + :h and pos_n between :n - :v and :n + :v) '
        'select %(c)s, viewer_id, pos_x, pos_y, pos_n, last_seen_at, last_seen_with from sciz.%(t)s join ici using (%(c)s) '
        'where viewer_id = any(:m) and last_seen_by = viewer_id and last_seen_at is not null and pos_x is not null and pos_y is not null and pos_n is not null' % {'t': table, 'c': cle}),
        {'m': list(vue), 'j': jours, 'x': x, 'y': y, 'n': n, 'h': h, 'v': v}).fetchall()
    avec = {(r[0], r[1], r[5]): r[6] for r in rows}
    vus = {i: p for i, p in dernieres(rows, starts, []).items() if abs(p[1] - x) <= h and abs(p[2] - y) <= h and abs(p[3] - n) <= v}
    if genre == 'trolls':
        d = _details('select b.id, b.nom, t.niv, t.race from sciz.being b join sciz.being_troll t on t.id = b.id where b.id = any(:i)', vus)
    else:
        d = _details('select b.id, b.nom, m.age from sciz.being b join sciz.being_mob m on m.id = b.id where b.id = any(:i) and m.mort is not true', vus)
        # Un suivant baptisé s'appelle « Gowap Apprivoisé [Ancêtre] Untel » : l'espèce seule, comme au bestiaire
        # L'appelant affiche une vue à jour de cette zone : ce qui disparaît sans mourir et n'y est pas n'existe plus
        d = {i: (n.split(' [')[0], a) for i, (n, a) in d.items() if not SANS_MORT.search(n)}
    vus = {i: p for i, p in vus.items() if i in d}
    surs = _ont_vu({(q, p[0]) for p in vus.values() for q in p[4]})
    par = {i: next((q for q in p[4] if (q, p[0]) in surs), None) for i, p in vus.items()}
    src = origines([(i, p[0], par[i], avec.get((i, par[i], p[0])), None) for i, p in vus.items()], vue)
    return [{'id': i, 'nom': d[i][0], **({'niv': d[i][1], 'race': d[i][2]} if genre == 'trolls' else {'age': d[i][1]}),
             'pos_x': p[1], 'pos_y': p[2], 'pos_n': p[3], 'vu_le': src[i][0], 'source': src[i][1]} for i, p in vus.items()]


def positions_connues(coterie, ids, jours=7):
    """{monstre ou trõll : dernière position vue par la coterie}"""
    vue, starts = coterie_sharers(coterie)[2], share_starts(coterie)
    out = {}
    for genre in ('trolls', 'monstres') if vue and ids else ():
        table, cle = VUS[genre]
        rows = sg.db.session.execute(text(
            'select %(c)s, viewer_id, pos_x, pos_y, pos_n, last_seen_at from sciz.%(t)s where %(c)s = any(:i) and viewer_id = any(:m) and last_seen_by = viewer_id '
            'and last_seen_at > now() - make_interval(days => :j) and pos_x is not null and pos_y is not null and pos_n is not null' % {'t': table, 'c': cle}),
            {'i': ids, 'm': list(vue), 'j': jours}).fetchall()
        out.update({i: {'pos_x': p[1], 'pos_y': p[2], 'pos_n': p[3], 'vu_le': p[0].strftime('%d/%m %Hh%M')} for i, p in dernieres(rows, starts, []).items()})
    return out


def _fiche(titre, lignes, lien=None, blason=None):
    return {'titre': titre, 'lien': lien or None, 'blason': blason or None, 'lignes': [[k, str(v).strip()] for k, v in lignes if v not in (None, '')]}


if __name__ == '__main__':   # python3 -m modules.carte
    assert des_piege(6, 25) == 15 and des_piege(None, 25) is None
    assert [texte_des(7, 7), texte_des(12, 15), texte_des(17, None), texte_des(None, 9)] == ['7D3 (~14)', '12-15D3 (~24-30)', '≥17D3', None]
    t = lambda h: datetime.datetime(2026, 12, 17, h)
    # Vue du trõll 1 à 12 h : elle couvre le monstre 10 sans le montrer (fantôme) ; le 11 est hors zone, le 12 vu avant le partage, le 13 vu depuis
    rows = [(10, 2, 1, 1, -5, t(8)), (11, 2, 50, 1, -5, t(8)), (12, 3, 0, 0, -5, t(6)), (13, 2, 2, 2, -5, t(13)), (20, 1, 0, 0, -9, t(12)), (10, 4, 2, 2, -5, t(7))]
    r = dernieres(rows, {1: None, 3: t(7)}, [(t(12), 0, 5, 0, 5, -9, -1)])
    assert {i: p[5] for i, p in r.items()} == {10: True, 11: False, 13: False, 20: False} and r[10][1:5] == (1, 1, -5, [2]), r
    # Zone du trõll 1 : son dernier appel seulement, sans les suivants ; celle du trõll 2 dépasse sa vue, elle est écartée
    sg.db = type('Db', (), {'session': type('S', (), {'execute': lambda self, *a: type('R', (), {'fetchall': lambda self: [(1, 5), (2, 1)]})()})()})
    _cache['suivants'] = (time.time() + 60, {30})
    l = {'monstres': [(10, 1, 0, 0, -5, t(8), True), (11, 1, 4, 3, -7, t(8), True), (30, 1, 90, 0, -5, t(8), True), (12, 1, 70, 0, -5, t(7), True), (13, 1, 60, 0, -5, t(8), False), (14, 2, 0, 0, -5, t(9), True), (15, 2, 9, 0, -5, t(9), True)]}
    assert zones_vues([1, 2], {1: t(8), 2: t(9)}, l) == [(t(8), 0, 4, 0, 3, -7, -5)], zones_vues([1, 2], {1: t(8), 2: t(9)}, l)
    assert [genre_lieu(n) for n in ('Puits', 'Nid', 'Grande Tanière (9)', 'Geyser du Feu', 'Téléporteur', 'Portail Démoniaque', 'Portail de Téléportation', "Porte d'Outre-Monde")] == ['danger', 'repaire', 'lieu', 'danger', 'transport', 'repaire', 'transport', 'repaire']
    assert [bool(PORTAIL.search(n)) for n in ('Portail de Téléportation', 'Sortie de Portail', 'Portail Démoniaque', 'Téléporteur')] == [True, True, False, False]
    assert SUIVANT.search('Gros Gowap Apprivoisé') and not SUIVANT.search('Gowap Sauvage') and fourchette((3, 3)) == '3' and fourchette((2, None), 'D6') == '2D6 au moins' and fourchette((250, 230)) == '230 à 250'
    assert [espece(n, ('Gnoll', 'Nécromant', 'Banshee', 'Rat Géant')) for n in ('Prince Elémentaire Magmatique', 'Petit Gnoll Alchimiste', 'Banshee Nécromante', 'Nécromant', 'Gros Rat Géant Coriace', 'Rat Gigantesque',
                'Balrog de Second Cercle', 'Sorcière Floue', 'Petit Nécromant')] == ['Elémentaire Magmatique', 'Gnoll', 'Banshee', 'Nécromant', 'Rat Géant', 'Rat', 'Balrog', 'Sorcière', 'Nécromant']
    f, g = (1, 2, -3), (4, 5, -6)
    assert provenance(t(8), f, [(1, t(8), *f), (2, t(9), *g)], [(7, t(9), *f), (6, t(7), *f)]) == (True, 7)
    assert provenance(t(8), f, [(2, t(9), *f)], []) == (False, None) and provenance(t(8), f, [], [(7, t(9), *f), (8, t(10), *f)]) == (False, None)
    print('OK')
