#!/usr/bin/env python3
#coding: utf-8
#
# Trõlls connus d'une coterie : recherche (auto-complétion) et fiche.
# Remplace la requête « %troll » de l'ancien Requester.
#
# On repart des sources, coterie par coterie, sans lire les lignes « réconciliées » (que SCIZ
# recopie d'une coterie à l'autre et qui feraient fuiter un profil partagé ailleurs) :
# - le profil (script public SP4) : seulement si le trõll est membre de la coterie et partage
#   « Mon profil » ; c'est sa propre ligne (viewer = trõll). Une valeur non vide du SP4 fait foi,
#   même si une AA plus récente existe ;
# - les AA faites par les membres qui partagent leurs événements : seulement pour un trõll hors de
#   la coterie, ou membre qui ne partage pas son profil (SP4) dans la coterie ;
# - sa position : la plus récente vue par un membre qui partage sa vue (ou par lui-même s'il partage
#   son profil), dans sa propre vue et depuis le début de son partage, avec la date et l'observateur.

# IMPORTS
from classes.being_troll import Troll
from classes.being_troll_private import TrollPrivate
from classes.event_aa import aaEvent
from classes.being import Being
from modules.sql_helper import unaccent
from modules import dla_mail
from sqlalchemy import cast, String, func
from sqlalchemy import text as sql_text
import math
import datetime, re
import modules.globals as sg

AA_CARACS = ('pdv', 'att', 'esq', 'deg', 'reg', 'arm', 'vue')
# Libellés de la fiche texte (gabarit TrollPrivate) par caractéristique
CARAC_LABELS = {'pdv': ('PdV',), 'att': ('Attaque',), 'esq': ('Esquive', 'Réflexe/Stabilité'), 'deg': ('Dégâts',),
                'reg': ('Régénération',), 'arm': ('Armure',), 'vue': ('Vue',)}


def share_starts(coterie):
    """Début du partage actif de chaque membre (None : sans date de début)."""
    return {p.user_id: p.start for p in coterie.partages_actifs or []}


def coterie_sharers(coterie):
    """Membres actifs qui partagent (profil, événements, vue)."""
    profile, events, view = set(), set(), set()
    for p in coterie.partages_actifs or []:
        if p.sharingProfile:
            profile.add(p.user_id)
        if p.sharingEvents:
            events.add(p.user_id)
        if p.sharingView:
            view.add(p.user_id)
    return profile, events, view


def combattus(ids, membres):
    """Parmi ces trõlls, ceux dont ces membres ont une AA ou un combat avec au moins un jet"""
    from modules.carte import _garde   # carte importe déjà ce module
    i, o = sorted(ids), sorted(membres)
    if not i or not o:
        return set()
    # shortcut: lit tous les combats de ces trõlls (200 000 lignes, 1 Go pour les ennemis d'Army Of Dead), gardé 30 min par processus ; à ranger en base si ça grossit
    return _garde(('combattus', tuple(i), tuple(o)), 1800, lambda: {t for t, in sg.db.session.execute(sql_text("""with b as materialized (
        select id, att_id, def_id from sciz.event_battle where (att_id = any(:i) or def_id = any(:i))
            and coalesce(att, esq, par, ref, deg, pdv, soin, sr, resi, stab, destab) is not null),
        c as materialized (select id, att_id as t from b union all select id, def_id from b
            union all select id, troll_id from sciz.event_aa where troll_id = any(:i))
        select distinct c.t from c join sciz.event e on e.id = c.id where c.t = any(:i) and e.owner_id = any(:o)"""), dict(i=i, o=o))})


def _own_sighting(row, starts):
    """(date, x, y, n, observateur) si la position de la ligne vient de la vue (ou du profil)
    de son propriétaire, depuis le début de son partage dans la coterie, et n'a pas été écrasée
    depuis par une réconciliation venue d'ailleurs."""
    if row.last_seen_at is None or row.pos_x is None or row.last_seen_by != row.viewer_id:
        return None
    start = starts.get(row.viewer_id)
    if start is not None and row.last_seen_at < start:
        return None
    if row.last_reconciliation_at is not None and row.last_reconciliation_at > row.last_seen_at \
            and row.last_reconciliation_by not in (None, row.viewer_id):
        return None
    return row.last_seen_at, row.pos_x, row.pos_y, row.pos_n, row.viewer_id


def search_trolls(text, limit=25):
    """Tous les trõlls connus de SCIZ dont le nom contient chaque mot tapé, ou dont le numéro
    commence par les chiffres tapés : [(id, nom, race, niv)], ceux dont le nom commence par le
    premier mot d'abord. Ce que la coterie sait du trõll n'est vérifié qu'à l'ouverture de la fiche."""
    text = (text or '').strip()
    # being contient aussi 1,7 million de monstres : borner being.id aux numéros de trõlls évite de filtrer tous leurs noms
    query = sg.db.session.query(Troll.id, Troll.nom, Troll.race, Troll.niv).filter(Troll.nom.isnot(None), Being.id < 300000)
    if text.isdigit():
        query = query.filter(cast(Troll.id, String).like(text + '%')).order_by(Troll.id)
    else:
        words = [w for w in (sg.flatten(p) for p in re.split(r'\W+', text)) if w]
        if not words:
            return []
        for w in words:
            query = query.filter(unaccent(Troll.nom).ilike('%' + w + '%'))
        query = query.order_by(unaccent(Troll.nom).ilike(words[0] + '%').desc(), func.lower(Troll.nom), Troll.id)
    return [tuple(r) for r in query.limit(limit).all()]


def _sp4_value(row, attr, aas_since):
    """Valeur exacte du SP4 pour une caractéristique de la ligne propre d'un trõll, ou None.
    SCIZ a fusionné des AA dans ces lignes (minimum relevé, maximum abaissé) : si min > max,
    on retrouve la valeur du SP4 en écartant la borne qui vient d'une AA postérieure."""
    lo, hi = getattr(row, 'base_' + attr + '_min'), getattr(row, 'base_' + attr + '_max')
    if lo is None or hi is None:
        return lo if hi is None else hi
    if lo == hi:
        return lo
    if lo < hi:
        return None
    aa_mins = [getattr(a, 'base_' + attr + '_min') for a in aas_since if getattr(a, 'base_' + attr + '_min') is not None]
    aa_maxs = [getattr(a, 'base_' + attr + '_max') for a in aas_since if getattr(a, 'base_' + attr + '_max') is not None]
    if aa_mins and lo == max(aa_mins):
        return hi
    if aa_maxs and hi == min(aa_maxs):
        return lo
    return None


class _CapaOnFiche:
    """Capacité vue à travers la fiche construite (pour le calcul de ses valeurs)."""
    def __init__(self, capa, fiche):
        self.metacapa, self.niv, self.percent, self.subtype = capa.metacapa, capa.niv, capa.percent, capa.subtype
        self.bonus, self.troll_private = capa.bonus, fiche


def troll_fiche(coterie, troll_id, brut=False):
    """Fiche d'un trõll telle que la coterie a le droit de la connaître.
    Renvoie (texte, trõll, capacités, sources) ou (None, None, [], {}) si elle ne le connaît pas.
    Capacités : [{'type': 'Compétence' | 'Sortilège', 'nom', 'niv', 'percent', 'values'}] (profil seulement).
    Sources : {'sp4': date, 'aa': (date, auteur), 'seen': (date, observateur), 'from_aa': {caracs}}.
    brut : la fiche (TrollPrivate hors session) à la place du texte."""
    session = sg.db.session
    profile, events, view = coterie_sharers(coterie)
    troll = session.get(Troll, troll_id)
    if troll is None:
        return None, None, [], {}
    own = session.get(TrollPrivate, (troll_id, troll_id)) if troll_id in profile else None
    if own is not None and own.last_sp4_update_at is None and own.last_seen_at is None:
        own = None
    aa = session.query(aaEvent).filter(aaEvent.troll_id == troll_id, aaEvent.owner_id.in_(events), aaEvent.time.isnot(None)) \
        .order_by(aaEvent.time.desc()).first() if events else None
    viewers = set(view) | ({troll_id} if own is not None else set())
    starts = share_starts(coterie)
    sightings = [s for s in (_own_sighting(r, starts) for r in session.query(TrollPrivate)
                             .filter(TrollPrivate.troll_id == troll_id, TrollPrivate.viewer_id.in_(viewers)).all()) if s] if viewers else []
    seen = max(sightings, key=lambda s: s[0]) if sightings else None
    if own is None and aa is None and seen is None:
        return None, None, [], {}

    # Fiche construite hors session (jamais enregistrée) : profil, puis AA, puis position
    tp = TrollPrivate()
    if own is not None:
        for col in TrollPrivate.__table__.columns:
            setattr(tp, col.key, getattr(own, col.key))
    tp.troll_id = tp.viewer_id = troll_id
    # Relations posées sans déclencher de backref (l'objet ne doit jamais entrer dans la session)
    tp.__dict__['troll'] = troll
    tp.__dict__['troll_privates_capas'] = []
    sp4_date = own.last_sp4_update_at if own is not None else None
    from_aa = set()
    aas_since = session.query(aaEvent).filter(aaEvent.troll_id == troll_id, aaEvent.time > sp4_date).all() if sp4_date else []
    for attr in AA_CARACS:
        # SP4 partagé et non vide : il fait foi. Sinon, l'AA d'un membre.
        v = _sp4_value(own, attr, aas_since) if sp4_date else None
        lo = hi = v
        if sp4_date is None and aa is not None:
            lo, hi = getattr(aa, 'base_' + attr + '_min'), getattr(aa, 'base_' + attr + '_max')
            if lo is not None or hi is not None:
                from_aa.add(attr)
        setattr(tp, 'base_' + attr + '_min', lo)
        setattr(tp, 'base_' + attr + '_max', hi)
    if own is None and aa is not None:
        tp.blessure = aa.blessure
    if not from_aa:
        aa = None  # profil complet : l'AA n'est pas utilisée, ni affichée en source
    # Position : la plus récente vue par un membre ; dates de la fiche
    tp.pos_x = tp.pos_y = tp.pos_n = None
    tp.last_seen_at = None
    if seen is not None:
        tp.last_seen_at, tp.pos_x, tp.pos_y, tp.pos_n, _ = seen
    tp.last_event_update_at = aa.time if aa is not None else None
    tp.last_reconciliation_at = None

    capas = []
    if own is not None:
        from classes.being_troll_private_capa import TrollPrivateCapa
        for c in sorted(own.troll_privates_capas or [], key=lambda c: (c.metacapa_id or 0, c.niv or 0)):
            if c.nom is None:
                continue
            try:
                # Même formule que TrollPrivateCapa.values, appliquée aux caractéristiques de la fiche
                values = TrollPrivateCapa.__dict__['values'].fget(_CapaOnFiche(c, tp))
            except Exception:
                values = None
            capas.append({'type': c.type, 'nom': c.nom, 'niv': c.niv, 'percent': c.percent, 'values': values or None})

    names = {t.id: t.nom for t in session.query(Troll).filter(Troll.id.in_(
        [x for x in ((aa.owner_id if aa is not None else None), (seen[4] if seen else None)) if x is not None])).all()}
    sources = {
        'sp4': sp4_date,
        'aa': (aa.time, '%s (%d)' % (names.get(aa.owner_id, 'Trõll'), aa.owner_id)) if aa is not None else None,
        'seen': (seen[0], '%s (%d)' % (names.get(seen[4], 'Trõll'), seen[4])) if seen is not None else None,
        'from_aa': {label for attr in from_aa for label in CARAC_LABELS[attr]},
    }
    if brut:
        return tp, troll, capas, sources
    with session.no_autoflush:
        text = sg.no.stringify(tp)
    return text, troll, capas, sources


def coterie_status(coterie, now=None, seul=None):
    """État des membres de la coterie, pour savoir qui peut jouer et quand (/sciz dla, /sciz pv).
    Profil (SP4) seulement pour les membres qui le partagent dans la coterie ; les autres sont
    listés à part, sans données. Renvoie (lignes triées, membres sans profil partagé), où chaque
    ligne est un dict (seul : pour ce membre seulement) : id, nom, pa, dla, dla_next, dla_passed, can_play, pdv, pdv_max, fatigue,
    concentration, bm_tour (minutes), states, sp4, reg_de (D3 de régénération), reg_bonus."""
    now = now or datetime.datetime.now()
    session = sg.db.session
    profile, events, view = coterie_sharers(coterie)
    members = {p.user_id for p in coterie.partages_actifs or []}
    if seul is not None:
        members, profile = members & {seul}, set(profile) & {seul}
    trolls = {t.id: t for t in session.query(Troll).filter(Troll.id.in_(members)).all()} if members else {}
    owns = {r.troll_id: r for r in session.query(TrollPrivate).filter(TrollPrivate.troll_id.in_(profile),
                                                                       TrollPrivate.viewer_id == TrollPrivate.troll_id).all()} if profile else {}
    # AA postérieures au SP4, pour retrouver un total de PV faussé par d'anciennes fusions d'AA
    oldest = min((r.last_sp4_update_at for r in owns.values() if r.last_sp4_update_at), default=None)
    aas = {}
    if oldest is not None:
        for a in session.query(aaEvent).filter(aaEvent.troll_id.in_(list(owns)), aaEvent.time > oldest).all():
            aas.setdefault(a.troll_id, []).append(a)
    rows, hidden = [], []
    for tid in members:
        troll, own = trolls.get(tid), owns.get(tid)
        nom = troll.nom if troll is not None else str(tid)
        if own is None or (own.last_sp4_update_at is None and own.next_dla is None):
            hidden.append({'id': tid, 'nom': nom})
            continue
        # Total de PV : mail d'activation de DLA ou SP4 ; à défaut, valeur du SP4 retrouvée sous les fusions d'AA
        pdv_max = own.pdv_max
        if pdv_max is None and own.last_sp4_update_at is not None:
            since = [a for a in aas.get(tid, []) if a.time > own.last_sp4_update_at]
            base = _sp4_value(own, 'pdv', since)
            pdv_max = base + (own.bonus_pdv_phy or 0) + (own.bonus_pdv_mag or 0) if base is not None else None
        dla, dla_next = own.next_dla, None
        if dla is not None:
            try:
                dla_next = own.estimate_dla
            except Exception:
                dla_next = None
        dla_passed = dla is not None and dla <= now
        states = []
        if troll is not None and getattr(troll, 'intangible', False): states.append('Intangible')
        if own.immobile: states.append('Immobilisé')
        if own.terre: states.append('À terre')
        if own.levite: states.append('Lévite')
        if own.camouflage: states.append('Camouflé')
        if own.invisible: states.append('Invisible')
        if own.course: states.append('En course')
        # Données trop anciennes : DLA inconnue, ou dépassée depuis plus d'un tour (profil non rafraîchi)
        stale = dla is None or (dla_passed and (dla_next is None or dla_next <= now))
        rows.append({
            'id': tid, 'nom': nom, 'pa': own.pa, 'dla': dla, 'dla_next': dla_next, 'dla_passed': dla_passed,
            'stale': stale, 'can_play': not stale and (dla_passed or (own.pa or 0) > 0),
            'pdv': own.pdv, 'pdv_max': pdv_max, 'fatigue': own.fatigue, 'concentration': own.concentration,
            'bm_tour': (own.bonus_tour_phy or 0) + (own.bonus_tour_mag or 0)
                       if own.bonus_tour_phy is not None or own.bonus_tour_mag is not None else None,
            'states': states, 'sp4': own.last_sp4_update_at, 'bms': None,
            'reg_de': own.base_reg_min, 'reg_bonus': (own.bonus_reg_phy or 0) + (own.bonus_reg_mag or 0),
            # Total des bonus et malus du profil (équipement et BM actifs à sa mise à jour), voir malus_status
            'bonus': dict({l: (getattr(own, 'bonus_%s_phy' % c) or 0) + (getattr(own, 'bonus_%s_mag' % c) or 0) for l, c in EQUIP_COLS.items()},
                          TOUR=own.bonus_tour_phy or 0),
        })
    # BM en cours et à venir : ceux du dernier mail d'activation de DLA de chaque membre
    if rows:
        by_id = {r['id']: r for r in rows}
        for o, bms, t in session.execute(sql_text(
                "SELECT m.o, l.bms, l.time FROM unnest(CAST(:ids AS int[])) AS m(o) CROSS JOIN LATERAL ("
                "  SELECT u.bms, e.time FROM event e JOIN event_user u ON u.id = e.id"
                "  WHERE e.owner_id = m.o AND e.sciz_type = 'Utilisateur' AND u.type = 'DLA activée' AND e.time IS NOT NULL"
                "  ORDER BY e.time DESC LIMIT 1) l"), {'ids': list(by_id)}).fetchall():
            by_id[o]['bms'], by_id[o]['activation'] = bms, t
        # BM reçus depuis cette activation (pas encore dans un mail de DLA), avec le décumul
        _add_received_bms(session, rows, events)
    # Ceux qui peuvent jouer maintenant d'abord, puis par prochaine DLA
    far = datetime.datetime.max
    rows.sort(key=lambda r: (r['stale'], not r['can_play'], r['dla'] or far, r['nom'].lower()))
    hidden.sort(key=lambda r: r['nom'].lower())
    return rows, hidden



# BM REÇUS DEPUIS LA DERNIÈRE ACTIVATION DE DLA -------------------------------------------------------
# Décumul (https://mountypedia.mountyhall.com/Mountyhall/Decumul) : effets de même nom actifs en même temps,
# pouvoirs de monstres compris. Le n-ième garde KEEP[n] % de son effet, arrondi à l'inférieur, au moins 1.
# À chaque activation, le jeu recalcule les rangs parmi les effets encore actifs, dans l'ordre de réception :
# quand le premier expire, les suivants remontent. Vérifié sur 295 mails de DLA (« Des effets vous font perdre
# N PV ») : 232 exacts, les autres à quelques PV (effet d'origine retrouvé à l'arrondi près).
DECUMUL_KEEP = {2: 67, 3: 40, 4: 25, 5: 15}
DECUMUL_KEEP_MIN = 10
RECUS_DAYS = 3
# Caractéristique avec une valeur seule, sans « \\ » : dans un sort ou une potion, c'est un bonus magique
_MAGIQUE = re.compile(r'\b((?:ATT|ESQ|DEG|REG|ARM|Armure|VUE)\s*:\s*)([+-]\d+)(?![\d\\%])')
_NUM = re.compile(r'([+-])(\d+)')


def _bm_key(nom):
    """Nom normalisé pour reconnaître un même effet (casse, accents, apostrophes)."""
    return re.sub(r'[^a-z0-9]', '', sg.flatten(nom or '').lower())


def decumul(effet, rang, inverse=False):
    """Effet réduit par le décumul au rang donné (1 = plein effet) ; inverse : effet d'origine d'un effet réduit
    (le plus petit possible, l'arrondi a perdu le reste)."""
    if rang <= 1:
        return effet
    k = DECUMUL_KEEP.get(rang, DECUMUL_KEEP_MIN)

    def calcul(m):
        v = int(m.group(2))
        if v == 0:
            return m.group(0)
        return m.group(1) + str(-(-v * 100 // k) if inverse else max(1, v * k // 100))
    return _NUM.sub(calcul, effet)


def actifs_reactivation(en_cours, a_venir, recus, tour=1):
    """BM actifs à la tour-ième activation à venir (1 = la prochaine), décumul recalculé : ceux du mail de DLA qui ont
    encore au moins `tour` tours (effet d'origine : 'brut', sinon déduit de leur rang dans ce mail), ceux à venir, puis ceux reçus depuis."""
    rangs, actifs = {}, []
    for b in en_cours:
        k = _bm_key(b.get('nom'))
        rangs[k] = rangs.get(k, 0) + 1
        if (b.get('tours') or 0) >= tour:
            actifs.append((b, b.get('brut') or decumul(b.get('effets') or '', rangs[k], inverse=True)))
    actifs += [(b, b.get('effets') or '') for b in a_venir if b.get('tours') is None or b['tours'] >= tour]
    actifs += [(b, b.get('brut') or b.get('effets') or '') for b in recus if (b.get('tours') or 0) >= tour]
    rangs, out = {}, []
    for b, brut in actifs:
        k = _bm_key(b.get('nom'))
        rangs[k] = rangs.get(k, 0) + 1
        out.append(dict(b, effets=decumul(brut, rangs[k])))
    return out


def retrouve_bruts(en_cours, recus):
    """Met dans 'brut' l'effet d'origine des BM du mail de DLA, d'après les mails de réception [(clé du nom, effet)] du plus
    ancien au plus récent : le mail de DLA donne l'effet réduit et arrondi (55 devient 13, d'où l'on ne déduirait que 52)."""
    rangs, debut = {}, {}
    for b in en_cours:
        k = _bm_key(b.get('nom'))
        rangs[k] = rangs.get(k, 0) + 1
        i = next((i for i in range(debut.get(k, 0), len(recus)) if recus[i][0] == k and decumul(recus[i][1], rangs[k]) == b.get('effets')), None)
        if i is not None:
            b['brut'], debut[k] = recus[i][1], i + 1


def _add_received_bms(session, rows, owners):
    """Ajoute à chaque ligne 'recus' : effets (avec une durée) des combats, sorts et potions dont le
    trõll est la cible, vus par les membres qui partagent leurs événements, depuis sa dernière
    activation de DLA ; décumul appliqué selon leur rang à la réception ('brut' : l'effet d'origine).
    Ceux d'avant servent à retrouver l'effet d'origine des BM de son mail de DLA."""
    for r in rows:
        r['recus'] = []
    # Seulement les membres dont la dernière activation est récente (un trõll inactif n'a rien reçu d'utile)
    recent = datetime.datetime.now() - datetime.timedelta(days=RECUS_DAYS)
    targets = {r['id']: r for r in rows if r.get('activation') is not None and r['activation'] > recent and not r.get('stale')}
    if not targets or not owners:
        return
    since = min(r['activation'] for r in targets.values()) - datetime.timedelta(days=RECUS_DAYS)
    found = session.execute(sql_text(
        "SELECT DISTINCT e.time, b.type, b.capa_effet, b.capa_tour, b.att_id, COALESCE(b.def_id, b.att_id) AS target "
        "FROM unnest(CAST(:owners AS int[])) AS m(o) CROSS JOIN LATERAL ("
        "  SELECT e.id, e.time FROM event e WHERE e.owner_id = m.o AND e.sciz_type = 'Combat' AND e.time > :since"
        "  ORDER BY e.time DESC LIMIT 500) e "
        "JOIN event_battle b ON b.id = e.id "
        "WHERE b.capa_effet IS NOT NULL AND b.capa_tour > 0 AND COALESCE(b.def_id, b.att_id) = ANY(:ids) "
        "AND b.type NOT ILIKE 'Prendre un portail%'"),
        {'owners': list(owners), 'since': since, 'ids': list(targets)}).fetchall()
    seen, avant = set(), {}
    for f in sorted(found, key=lambda f: f.time):
        r = targets[f.target]
        key = (f.target, f.time, _bm_key(f.type), f.capa_effet)
        if key in seen:
            continue
        seen.add(key)
        nom = (f.type or '').strip()
        effet = re.sub(r'\s*\|\s*(Effet de zone|Effet immédiat[^|]*|Durée\s*:[^|]*)', '', f.capa_effet).strip(' |')
        if f.att_id is not None and not Being.is_mob(f.att_id):
            effet = _MAGIQUE.sub(lambda m: m.group(1) + '+0\\' + m.group(2), effet)
        if f.time <= r['activation']:
            avant.setdefault(f.target, []).append((_bm_key(nom), effet))
            continue
        bms = r.get('bms') or {}
        same = [b for b in (bms.get('en_cours') or []) + (bms.get('a_venir') or []) if _bm_key(b.get('nom')) == _bm_key(nom)]
        rang = 1 + len(same) + sum(1 for x in r['recus'] if _bm_key(x['nom']) == _bm_key(nom))
        r['recus'].append({'nom': nom, 'effets': decumul(effet, rang), 'brut': effet, 'tours': f.capa_tour, 'rang': rang, 'time': f.time})
    for tid, recus in avant.items():
        retrouve_bruts((targets[tid].get('bms') or {}).get('en_cours') or [], recus)


# TOTAUX DES BM ------------------------------------------------------------------------------------
BM_LABELS = {'att': 'ATT', 'attaque': 'ATT', 'esq': 'ESQ', 'esquive': 'ESQ', 'deg': 'DEG', 'degats': 'DEG',
             'reg': 'REG', 'regeneration': 'REG', 'arm': 'ARM', 'armure': 'ARM', 'vue': 'VUE', 'pvmax': 'PVMAX',
             'pv': 'PV', 'tour': 'TOUR', 'rm': 'RM', 'mm': 'MM', 'fatigue': 'Fatigue', 'concentration': 'Concentration',
             'deatt': 'Dé ATT', 'deesq': 'Dé ESQ', 'dedeg': 'Dé DEG'}
BM_ORDER = ['ATT', 'Dé ATT', 'ESQ', 'Dé ESQ', 'DEG', 'Dé DEG', 'REG', 'ARM', 'VUE', 'PVMAX', 'PV', 'RM', 'MM', 'TOUR',
            'Fatigue', 'Concentration']


# Caractéristiques où une hausse est un malus (tour plus long, fatigue)
BM_HAUSSE_MALUS = ('TOUR', 'Fatigue')


def bm_sum(bms, malus_only=False):
    """Total des effets d'une liste de BM, par caractéristique : [(libellé, texte)].
    « ATT : +0\\-5 » est physique \\ magique : les deux parts sont gardées et affichées
    (« ATT +0\\-5 ») ; une valeur seule (« REG : +3 ») est une valeur sans distinction."""
    totals = {}
    for b in bms:
        for item in (b.get('effets') or '').split('|'):
            m = dla_mail._re('bm_item').match(item)
            if not m:
                continue
            label = BM_LABELS.get(re.sub(r'[^a-z]', '', sg.flatten(m.group('l')).lower()))
            v = dla_mail._re('bm_valeur').match(m.group('v').replace(' ', ''))
            if label is None or not v:
                continue
            t = totals.setdefault((label, v.group('u') or ''), {'phy': 0, 'mag': 0, 'seul': 0, 'split': False})
            if v.group('b') is not None:
                t['phy'] += int(v.group('a'))
                t['mag'] += int(v.group('b'))
                t['split'] = True
            else:
                t['seul'] += int(v.group('a'))
    if malus_only:
        # Ne garder que la part défavorable de chaque total (physique et magique séparément)
        for (label, unit), t in totals.items():
            keep = (lambda x: max(x, 0)) if label in BM_HAUSSE_MALUS else (lambda x: min(x, 0))
            if unit == 'min':
                v = keep(t['phy'] + t['mag'] + t['seul'])
                t.update(phy=0, mag=0, seul=v)
            else:
                t.update(phy=keep(t['phy']), mag=keep(t['mag']), seul=keep(t['seul']))
    res = []
    for (label, unit), t in sorted(totals.items(), key=lambda kv: BM_ORDER.index(kv[0][0]) if kv[0][0] in BM_ORDER else 99):
        if unit == 'min':
            v = t['phy'] + t['mag'] + t['seul']
            if v:
                res.append((label, ('-' if v < 0 else '+') + '%dh%02d' % (abs(v) // 60, abs(v) % 60)))
            continue
        parts = []
        if t['split'] and (t['phy'] or t['mag']):
            parts.append('%+d\\%+d' % (t['phy'], t['mag']))
        if t['seul']:
            parts.append('%+d' % t['seul'])
        if parts and label.startswith('Dé '):   # « DEG +2 » puis « Dé DEG +20 % » : « DEG +2 +20%D3 »
            label, v = label[3:], ' '.join(p + '%' for p in parts) + ('D3' if label == 'Dé DEG' else 'D6')
            res.append((label, res.pop()[1] + ' ' + v if res and res[-1][0] == label else v))
        elif parts:
            res.append((label, ' '.join(parts) + (' ' + unit if unit else '')))
    return res


def bm_totals(row, malus_only=False):
    """(totaux actuels, totaux à la prochaine activation) des BM d'un membre de la coterie :
    BM en cours de son dernier mail de DLA, plus ceux reçus depuis (décumul appliqué) ; à la
    prochaine activation, les BM à 0 tour tombent, les BM non encore actifs commencent et le décumul est recalculé."""
    bms = row.get('bms') or {}
    en_cours, a_venir, recus = bms.get('en_cours') or [], bms.get('a_venir') or [], row.get('recus') or []
    now = bm_sum(en_cours + recus, malus_only)
    nxt = bm_sum(actifs_reactivation(en_cours, a_venir, recus), malus_only)
    return now, nxt


def bms_du_profil(row):
    """BM déjà compris dans les totaux du profil (row['reg_bonus'], row['bonus']) : ceux actifs à sa dernière mise à jour,
    par le mail d'activation de DLA ou le script public"""
    maj = max([t for t in (row.get('activation'), row.get('sp4')) if t] or [datetime.datetime.now()])
    return ((row.get('bms') or {}).get('en_cours') or []) + [b for b in row.get('recus') or [] if b['time'] <= maj]


def reg_pv_tours(row, n=5):
    """[(bonus de REG, PV, malus de REG, perte de PV)] aux n prochaines activations, décumul recalculé à chacune :
    équipement et BM pour la REG, BM pour les PV ; les malus seuls (BM défavorables) à part"""
    bms = row.get('bms') or {}
    equip = (row.get('reg_bonus') or 0) - bm_valeur(bm_sum(bms_du_profil(row)), 'REG')
    out = []
    for tour in range(1, n + 1):
        actifs = actifs_reactivation(bms.get('en_cours') or [], bms.get('a_venir') or [], row.get('recus') or [], tour)
        t, m = bm_sum(actifs), bm_sum(actifs, malus_only=True)
        out.append((equip + bm_valeur(t, 'REG'), bm_valeur(t, 'PV'), bm_valeur(m, 'REG'), bm_valeur(m, 'PV')))
    return out


def bm_valeur(totaux, label):
    """Valeur chiffrée d'un total de bm_sum : « REG +0\\-2 » -> -2 ; 0 s'il n'y en a pas (ou s'il est en dés)"""
    return sum(sum(int(x) for x in re.findall(r'[+-]\d+', v)) for l, v in totaux
               if l == label and re.fullmatch(r'[+-]\d+(?:\\[+-]\d+)?', v))


# /sciz status : malus nets, bonus et malus de l'équipement et des BM compensés
STATUS_CACHE = ('Fatigue', 'Concentration', 'PV', 'REG', 'PVMAX')   # déjà affichés (FAT, CONC) ou dans /sciz pv
EQUIP_COLS = {'ATT': 'att', 'ESQ': 'esq', 'DEG': 'deg', 'VUE': 'vue', 'ARM': 'arm'}   # RM, MM : en points dans le profil, en % dans les BM


def bm_nets(totaux):
    """{libellé: [valeur, unité, {dé: %}]} d'un total de bm_sum, physique, magique et sans distinction additionnés"""
    d = {}
    for l, v in totaux:
        if l in STATUS_CACHE:
            continue
        x = d.setdefault(l, [0, '', {}])
        for m in re.finditer(r'([+-]\d+)%(D[36])', v):
            x[2][m.group(2)] = x[2].get(m.group(2), 0) + int(m.group(1))
        v = re.sub(r'\s*[+-]\d+%D[36]', '', v)
        h = re.fullmatch(r'([+-])(\d+)h(\d\d)', v)
        if h:
            x[0] += (1 if h.group(1) == '+' else -1) * (int(h.group(2)) * 60 + int(h.group(3)))
            x[1] = ' min'
        else:
            x[0] += sum(int(y) for y in re.findall(r'[+-]\d+', v))
            x[1] = '%' if '%' in v else x[1]
    return d


def malus_texte(d, tout=False):
    """« ATT -12 ESQ -3 DEG -20%D3 » : seulement ce qui reste défavorable (pour TOUR, une hausse) ; tout : les bonus aussi"""
    res = []
    for l in BM_ORDER:
        if l not in d:
            continue
        n, unit, des = d[l]
        t = ['%+d%s' % (n, unit)] if (n != 0 if tout else n > 0 if l in BM_HAUSSE_MALUS else n < 0) else []
        t += ['%+d%%%s' % (v, k) for k, v in des.items() if v < 0 or tout and v]
        if t:
            res.append(l + ' ' + ' '.join(t))
    return ' '.join(res)


def malus_status(row):
    """(malus nets actuels, au prochain tour) d'un membre. Équipement = total du profil moins les BM actifs à sa mise à jour
    (mail d'activation de DLA ou script public) ; vérifié : le total retrouve « l'ensemble de vos Bonus-Malus » du mail."""
    actifs = bm_nets(bm_sum(bms_du_profil(row)))
    equip = {l: v - (actifs[l][0] if l in actifs else 0) for l, v in (row.get('bonus') or {}).items()}

    def total(totaux):
        d = {l: [v, ' min' if l == 'TOUR' else '', {}] for l, v in equip.items()}
        for l, (n, unit, des) in bm_nets(totaux).items():
            x = d.setdefault(l, [0, unit, {}])
            x[0], x[2] = x[0] + n, des
        return malus_texte(d)
    now, nxt = bm_totals(row)
    return total(now), total(nxt)


REPORT_MAX = datetime.timedelta(days=2)   # au-delà, profil trop ancien


def recente(row, now):
    return row['dla'] is not None and (not row['stale'] or now - row['dla'] <= REPORT_MAX)


_gras = lambda t: re.sub(r'\b(ATT|ESQ|DEG|ARM|VUE|RM|MM|TOUR)\b', r'**\1**', t)


def statut(row):
    """« À terre | **CONC** +10% | **FAT** 12 | **ATT** -3 → **ATT** -1 » : état, puis malus nets, et ceux du prochain tour
    s'ils changent ; vide s'il n'y a rien à signaler"""
    parts = list(row['states'])
    if row['concentration']:
        parts.append('**CONC** %+d%%' % row['concentration'])
    if row['fatigue']:
        parts.append('**FAT** %s' % row['fatigue'])
    cur, nxt = map(_gras, malus_status(row))
    malus = ' → '.join(x for x in (cur, nxt if nxt != cur else '') if x)
    parts += ['→ ' + malus if not cur else malus] if malus else []
    return ' | '.join(parts)


def cases_statut(row):
    """[(titre, valeur)] : le statut en cases, les bonus et malus hors équipement et mouches, et les pertes de PV à venir s'il y en a"""
    cur, nxt = (_gras(malus_texte(bm_nets(t), tout=True)) for t in bm_totals(row))
    etat = row['states'] + (['concentration %+d %%' % row['concentration']] if row['concentration'] else [])
    cases = [('État', ', '.join(etat) or 'Normal'), ('Fatigue', str(row['fatigue'] or 0)),
             ('Bonus/Malus', (cur or 'Aucun') + ('\nProchaine DLA : ' + (nxt or 'aucun') if nxt != cur else ''))]
    pv = pv_a_venir(row)
    return cases + ([('PV à venir', pv)] if pv else [])


def statut_troll(coterie, troll_id):
    """Les cases du statut d'un membre qui partage son profil ; None pour un autre trõll ou un profil trop ancien"""
    rows = coterie_status(coterie, seul=troll_id)[0]
    return cases_statut(rows[0]) if rows and recente(rows[0], datetime.datetime.now()) else None


PV_TOURS = 5   # /sciz pv : activations à venir regardées


def pv_suite(row):
    """(reg_pv_tours, [« T+2 **PV** -58 »]) : activations suivantes, écrites seulement si elles font perdre des PV ou si la
    régénération estimée (2 PV par D3 en moyenne, plus les bonus) y serait négative ; seul ce qui est en cause est écrit"""
    tours, de, suite = reg_pv_tours(row, PV_TOURS), row['reg_de'], []
    for i, (g, x, _, _) in enumerate(tours[1:], 2):
        t = (' **REG** %sD3 %+d' % ('?' if de is None else de, g) if 2 * (de or 0) + g < 0 else '') + (' **PV** %+d' % x if x < 0 else '')
        if t:
            suite.append('T+%d' % i + t)
    return tours, suite


def menace(row):
    """Danger d'un membre, celui de /sciz pv : tours et suite de pv_suite, PV à la réactivation (lo : pire cas, hi), bas : le plus bas des PV
    actuels et du pire cas, mort : le pire cas tue, plein : au maximum, encore après la réactivation dans le pire cas, et sans perte ensuite"""
    tours, suite = pv_suite(row)
    reg, pv = tours[0][:2]
    p, m = row['pdv'], row['pdv_max']
    lo, hi = pv_reactivation(p, m, row['reg_de'], reg, pv)
    return {'tours': tours, 'suite': suite, 'lo': lo, 'hi': hi, 'mort': lo is not None and lo <= 0,
            'bas': min(p, lo) if p is not None and lo is not None else p,
            'plein': p is not None and bool(m) and p >= m and (lo >= m if lo is not None else pv >= 0 and reg >= 0) and all(x[1] >= 0 for x in tours[1:])}


def pv_a_venir(row):
    """Les chiffres de /sciz pv d'un membre qui a un malus de PV ou de REG à une prochaine activation, sinon None"""
    tours, suite = pv_suite(row)
    if not any(r < 0 or p < 0 for _, _, r, p in tours):
        return None
    reg, pv, malus, _ = tours[0]
    lo, hi = pv_reactivation(row['pdv'], row['pdv_max'], row['reg_de'], reg, pv)
    return '\n'.join(['**REG** %sD3 %+d' % ('?' if row['reg_de'] is None else row['reg_de'], reg) + (' (dont malus %+d)' % malus if malus else '') + (' | **PV** %+d' % pv if pv else '')]
                     + ([] if lo is None else ['À la réactivation : %s PV' % (max(lo, 0) if lo == hi else '%d à %d' % (max(lo, 0), max(hi, 0)))])
                     + ([' | '.join(suite)] if suite else []))


def pv_reactivation(pdv, pdv_max, de, reg, pv):
    """PV à la prochaine activation, (pire cas, meilleur cas) : régénération de « de » D3 plus « reg », plus « pv » (pertes
    dues aux BM qui ont encore au moins 1 tour : vérifié sur les mails de DLA successifs). Le tout s'applique aux PV actuels,
    même au-delà du maximum (soin), puis le résultat est ramené au maximum."""
    if pdv is None or de is None:
        return None, None
    pv_a = lambda d: min(pdv + max(1, d + reg) + pv, pdv_max or math.inf)   # même très malusé, le jeu régénère d'au moins 1
    return pv_a(de), pv_a(3 * de)


if __name__ == '__main__':   # python3 -m modules.troll_lookup
    assert pv_reactivation(371, 431, 12, 7, 0) == (390, 414)
    assert pv_reactivation(246, 235, 10, 5, -102) == (159, 179)          # PV au-dessus du maximum : ils amortissent la perte
    assert pv_reactivation(260, 235, 2, 0, -20) == (235, 235)            # puis ramenés au maximum
    assert pv_reactivation(285, 285, 28, 7, -30) == (285, 285)
    assert pv_reactivation(100, 200, 6, -28, -10) == (91, 91) and pv_reactivation(100, 200, 3, -5, 0) == (101, 104)
    assert pv_reactivation(20, 200, 2, 0, -40) == (-18, -14)              # mort au pire cas
    assert pv_reactivation(None, 200, 2, 0, 0) == (None, None) and pv_reactivation(50, None, 1, 0, 0) == (51, 53)
    d = bm_nets([('ATT', '+0\\-70'), ('DEG', '+0\\+4 -20%D3'), ('ESQ', '+0\\-16 -8'), ('RM', '-16 %'), ('TOUR', '+1h30'), ('Fatigue', '+15')])
    assert d == {'ATT': [-70, '', {}], 'DEG': [4, '', {'D3': -20}], 'ESQ': [-24, '', {}], 'RM': [-16, '%', {}], 'TOUR': [90, ' min', {}]}, d
    assert malus_texte(d) == 'ATT -70 ESQ -24 DEG -20%D3 RM -16% TOUR +90 min', malus_texte(d)
    assert malus_texte({'ATT': [12, '', {}], 'TOUR': [-30, ' min', {}]}) == ''   # bonus seuls : rien
    assert malus_texte({'ATT': [12, '', {'D6': 20}], 'ESQ': [0, '', {}], 'TOUR': [-30, ' min', {}]}, tout=True) == 'ATT +12 +20%D6 TOUR -30 min'
    import yaml
    sg.regex = yaml.safe_load(open('confs/sciz_regex.yaml', encoding='utf-8'))
    r = {'pdv': 200, 'pdv_max': 300, 'reg_de': 10, 'reg_bonus': 5, 'bms': {'en_cours': [{'nom': 'Mortification', 'effets': 'PV : -30', 'tours': 2}]}}
    assert pv_a_venir(r) == '**REG** 10D3 +5 | **PV** -30\nÀ la réactivation : 185 à 205 PV\nT+2 **PV** -30', pv_a_venir(r)
    assert pv_a_venir(dict(r, bms=None)) is None
    # Le total du profil (42) compte déjà la potion (31) : elle ne s'ajoute pas, et part avec son dernier tour
    p = dict(r, reg_bonus=42, bms={'en_cours': [{'nom': 'Frimas', 'effets': 'REG : +0\\+31', 'tours': 1}]})
    assert [t[0] for t in reg_pv_tours(p, 2)] == [42, 11], reg_pv_tours(p, 2)
    d = [menace(dict(r, **x)) for x in ({}, {'bms': None}, {'bms': None, 'pdv': 300}, {'pdv': 300}, {'pdv': 10})]
    assert [(x['bas'], x['mort'], x['plein']) for x in d] == [(185, False, False), (200, False, False), (300, False, True), (285, False, False), (-5, True, False)], d
    # Guldur, 20/12 : six Mortifications de monstres reçues, le jeu en retire 40 PV et non 102
    assert [decumul('PV : -%d' % v, i + 1) for i, v in enumerate((19, 16, 10, 11, 28, 18))] == ['PV : -19', 'PV : -10', 'PV : -4', 'PV : -2', 'PV : -4', 'PV : -1']
    assert decumul('PV : -5', 3, inverse=True) == 'PV : -13' and decumul('ATT : +0\\-10', 2, inverse=True) == 'ATT : +0\\-15'
    # Une Mortification de -13 réduite à -5 au 3e rang repasse à -13 quand les deux premières expirent ; une reçue depuis suit
    m = lambda e, t: {'nom': 'Mortification', 'effets': e, 'tours': t}
    a = actifs_reactivation([m('PV : -15', 0), m('PV : -11', 0), m('PV : -5', 1)], [], [dict(m('PV : -17', 2), brut='PV : -17')])
    assert [x['effets'] for x in a] == ['PV : -13', 'PV : -11'], a
    # Au tour d'après, seule reste la reçue (2 tours) : elle repasse au 1er rang
    a = actifs_reactivation([m('PV : -15', 0), m('PV : -11', 0), m('PV : -5', 1)], [], [dict(m('PV : -17', 2), brut='PV : -17')], 2)
    assert [x['effets'] for x in a] == ['PV : -17'], a
    assert [x['effets'] for x in actifs_reactivation([m('PV : -30', 2)], [], [], 3)] == []
    # Pétrìchőre, 29/12 : la 4e Mortification, 13 dans le mail de DLA, valait 55 à la réception et non 52
    l = [m('PV : -42', 0), m('PV : -13', 0), m('PV : -9', 0), m('PV : -13', 1)]
    retrouve_bruts(l, [('mortification', 'PV : -%d' % v) for v in (42, 20, 23, 55)])
    a = actifs_reactivation(l, [], [dict(m('PV : -6', 3), brut='PV : -45'), dict(m('PV : -5', 3), brut='PV : -58')])
    assert [x['effets'] for x in a] == ['PV : -55', 'PV : -30', 'PV : -23'], a
    assert bm_valeur([('REG', '+0\\-2'), ('PV', '-36'), ('DEG', '+2 +20%D3')], 'REG') == -2 and bm_valeur([('PV', '-4 D3')], 'PV') == 0
    print('OK')
