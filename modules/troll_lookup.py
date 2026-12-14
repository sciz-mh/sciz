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
from sqlalchemy import and_, or_, cast, String, Integer, func, select
from sqlalchemy import text as sql_text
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


def search_trolls(coterie, text, limit=25):
    """Trõlls connus de la coterie (profil partagé, AA d'un membre, vu par un membre) dont le nom
    contient chaque mot tapé, ou dont le numéro commence par les chiffres tapés.
    Renvoie [(id, nom, race, niv)], ceux dont le nom commence par le premier mot d'abord."""
    profile, events, view = coterie_sharers(coterie)
    text = (text or '').strip()
    if text.isdigit():
        name_filter, first = cast(Troll.id, String).like(text + '%'), None
    else:
        words = [w for w in (sg.flatten(p) for p in re.split(r'\W+', text)) if w]
        if not words:
            return []
        name_filter, first = and_(*[unaccent(Troll.nom).ilike('%' + w + '%') for w in words]), words[0]
    session = sg.db.session
    found = {}
    # Membres qui partagent leur profil
    if profile:
        # leur propre ligne doit exister (profil ou position), comme dans troll_fiche
        for r in session.query(Troll.id, Troll.nom, Troll.race, Troll.niv) \
                .join(TrollPrivate, and_(TrollPrivate.troll_id == Troll.id, TrollPrivate.viewer_id == Troll.id)) \
                .filter(Troll.id.in_(profile), or_(TrollPrivate.last_sp4_update_at.isnot(None), TrollPrivate.last_seen_at.isnot(None)),
                        name_filter).all():
            found[r[0]] = r
    # Cibles d'une AA d'un membre qui partage ses événements
    if events:
        # Cibles des AA des membres, via l'index event_owner_type_time (owner_id, sciz_type, …)
        targets = sql_text('SELECT DISTINCT a.troll_id FROM event e JOIN event_aa a ON a.id = e.id '
                       'WHERE e.owner_id = ANY(:owners) AND e.sciz_type = :aa').bindparams(owners=list(events), aa='Analyse Anatomique') \
            .columns(troll_id=Integer).subquery()
        for r in session.query(Troll.id, Troll.nom, Troll.race, Troll.niv) \
                .filter(Troll.id.in_(select(targets.c.troll_id)), name_filter).limit(200).all():
            found[r[0]] = r
    # Vus par un membre dans sa propre vue
    if view:
        starts = share_starts(coterie)
        since = or_(*[and_(TrollPrivate.viewer_id == v, TrollPrivate.last_seen_at >= starts[v]) if starts.get(v) is not None
                      else TrollPrivate.viewer_id == v for v in view])
        for r in session.query(Troll.id, Troll.nom, Troll.race, Troll.niv) \
                .join(TrollPrivate, TrollPrivate.troll_id == Troll.id) \
                .filter(TrollPrivate.viewer_id.in_(view), TrollPrivate.last_seen_by == TrollPrivate.viewer_id,
                        TrollPrivate.pos_x.isnot(None), TrollPrivate.last_seen_at.isnot(None),
                        # même règle que _own_sighting : position non écrasée depuis par une réconciliation venue d'ailleurs
                        or_(TrollPrivate.last_reconciliation_at.is_(None), TrollPrivate.last_reconciliation_at <= TrollPrivate.last_seen_at,
                            TrollPrivate.last_reconciliation_by.is_(None), TrollPrivate.last_reconciliation_by == TrollPrivate.viewer_id),
                        since, name_filter).distinct().limit(200).all():
            found[r[0]] = r
    rows = list(found.values())
    rows.sort(key=lambda r: (first is not None and not sg.flatten(r[1] or '').startswith(first), (r[1] or '').lower(), r[0]))
    return rows[:limit]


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


def troll_fiche(coterie, troll_id):
    """Fiche d'un trõll telle que la coterie a le droit de la connaître.
    Renvoie (texte, trõll, capacités, sources) ou (None, None, [], {}) si elle ne le connaît pas.
    Capacités : [{'type': 'Compétence' | 'Sortilège', 'nom', 'niv', 'percent', 'values'}] (profil seulement).
    Sources : {'sp4': date, 'aa': (date, auteur), 'seen': (date, observateur), 'from_aa': {caracs}}."""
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
        'aa': (aa.time, names.get(aa.owner_id, str(aa.owner_id))) if aa is not None else None,
        'seen': (seen[0], names.get(seen[4], str(seen[4]))) if seen is not None else None,
        'from_aa': {label for attr in from_aa for label in CARAC_LABELS[attr]},
    }
    with session.no_autoflush:
        text = sg.no.stringify(tp)
    return text, troll, capas, sources


def coterie_status(coterie, now=None):
    """État des membres de la coterie, pour savoir qui peut jouer et quand (/sciz coterie).
    Profil (SP4) seulement pour les membres qui le partagent dans la coterie ; les autres sont
    listés à part, sans données. Renvoie (lignes triées, membres sans profil partagé), où chaque
    ligne est un dict : id, nom, pa, dla, dla_next, dla_passed, can_play, pdv, pdv_max, fatigue,
    concentration, bm_tour (minutes), states, sp4."""
    now = now or datetime.datetime.now()
    session = sg.db.session
    profile, events, view = coterie_sharers(coterie)
    members = {p.user_id for p in coterie.partages_actifs or []}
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
        # Total de PV incohérent avec les PV actuels (profil ancien) : on ne l'affiche pas
        if pdv_max is not None and own.pdv is not None and own.pdv > pdv_max:
            pdv_max = None
        rows.append({
            'id': tid, 'nom': nom, 'pa': own.pa, 'dla': dla, 'dla_next': dla_next, 'dla_passed': dla_passed,
            'stale': stale, 'can_play': not stale and (dla_passed or (own.pa or 0) > 0),
            'pdv': own.pdv, 'pdv_max': pdv_max, 'fatigue': own.fatigue, 'concentration': own.concentration,
            'bm_tour': (own.bonus_tour_phy or 0) + (own.bonus_tour_mag or 0)
                       if own.bonus_tour_phy is not None or own.bonus_tour_mag is not None else None,
            'states': states, 'sp4': own.last_sp4_update_at, 'bms': None,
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
# Décumul (https://mountypedia.mountyhall.com/Mountyhall/Decumul) : sortilèges, potions et parchemins
# de même nom reçus par un trõll (pas les pouvoirs de monstres) ; réduction selon le rang, arrondie à
# l'inférieur, minimum 1.
DECUMUL = {2: 0.33, 3: 0.60, 4: 0.75, 5: 0.85}
RECUS_DAYS = 3
# Caractéristique avec une valeur seule, sans « \\ » : dans un sort ou une potion, c'est un bonus magique
_MAGIQUE = re.compile(r'\b((?:ATT|ESQ|DEG|REG|ARM|Armure|VUE)\s*:\s*)([+-]\d+)(?![\d\\%])')
DECUMUL_MAX = 0.90
_NUM = re.compile(r'([+-])(\d+)')


def _bm_key(nom):
    """Nom normalisé pour reconnaître un même effet (casse, accents, apostrophes)."""
    return re.sub(r'[^a-z0-9]', '', sg.flatten(nom or '').lower())


def decumul(effet, rang):
    """Effet réduit par le décumul au rang donné (1 = plein effet)."""
    if rang <= 1:
        return effet
    r = DECUMUL.get(rang, DECUMUL_MAX)

    def reduce(m):
        v = int(m.group(2))
        if v == 0:
            return m.group(0)
        return m.group(1) + str(max(0, v - max(1, int(v * r))))
    return _NUM.sub(reduce, effet)


def _add_received_bms(session, rows, owners):
    """Ajoute à chaque ligne 'recus' : effets (avec une durée) des combats, sorts et potions dont le
    trõll est la cible, vus par les membres qui partagent leurs événements, depuis sa dernière
    activation de DLA ; décumul appliqué aux effets venant d'un trõll (sorts, potions, parchemins)."""
    for r in rows:
        r['recus'] = []
    # Seulement les membres dont la dernière activation est récente (un trõll inactif n'a rien reçu d'utile)
    recent = datetime.datetime.now() - datetime.timedelta(days=RECUS_DAYS)
    targets = {r['id']: r for r in rows if r.get('activation') is not None and r['activation'] > recent and not r.get('stale')}
    if not targets or not owners:
        return
    since = min(r['activation'] for r in targets.values())
    found = session.execute(sql_text(
        "SELECT DISTINCT e.time, b.type, b.capa_effet, b.capa_tour, b.att_id, COALESCE(b.def_id, b.att_id) AS target "
        "FROM unnest(CAST(:owners AS int[])) AS m(o) CROSS JOIN LATERAL ("
        "  SELECT e.id, e.time FROM event e WHERE e.owner_id = m.o AND e.sciz_type = 'Combat' AND e.time > :since"
        "  ORDER BY e.time DESC LIMIT 500) e "
        "JOIN event_battle b ON b.id = e.id "
        "WHERE b.capa_effet IS NOT NULL AND b.capa_tour > 0 AND COALESCE(b.def_id, b.att_id) = ANY(:ids) "
        "AND b.type NOT ILIKE 'Prendre un portail%'"),
        {'owners': list(owners), 'since': since, 'ids': list(targets)}).fetchall()
    seen = set()
    for f in sorted(found, key=lambda f: f.time):
        r = targets[f.target]
        key = (f.target, f.time, _bm_key(f.type), f.capa_effet)
        if f.time <= r['activation'] or key in seen:
            continue
        seen.add(key)
        nom = (f.type or '').strip()
        effet = re.sub(r'\s*\|\s*(Effet de zone|Durée\s*:[^|]*)', '', f.capa_effet).strip(' |')
        rang = 1
        if f.att_id is not None and not Being.is_mob(f.att_id):
            effet = _MAGIQUE.sub(lambda m: m.group(1) + '+0\\' + m.group(2), effet)
            bms = r.get('bms') or {}
            same = [b for b in (bms.get('en_cours') or []) + (bms.get('a_venir') or []) if _bm_key(b.get('nom')) == _bm_key(nom)]
            rang = 1 + len(same) + sum(1 for x in r['recus'] if _bm_key(x['nom']) == _bm_key(nom))
        r['recus'].append({'nom': nom, 'effets': decumul(effet, rang), 'tours': f.capa_tour, 'rang': rang, 'time': f.time})


# TOTAUX DES BM ------------------------------------------------------------------------------------
BM_LABELS = {'att': 'ATT', 'attaque': 'ATT', 'esq': 'ESQ', 'esquive': 'ESQ', 'deg': 'DEG', 'degats': 'DEG',
             'reg': 'REG', 'regeneration': 'REG', 'arm': 'ARM', 'armure': 'ARM', 'vue': 'VUE', 'pvmax': 'PVMAX',
             'pv': 'PV', 'tour': 'TOUR', 'rm': 'RM', 'mm': 'MM', 'fatigue': 'Fatigue', 'concentration': 'Concentration',
             'deatt': 'Dé ATT', 'deesq': 'Dé ESQ', 'dedeg': 'Dé DEG'}
BM_ORDER = ['ATT', 'Dé ATT', 'ESQ', 'Dé ESQ', 'DEG', 'Dé DEG', 'REG', 'ARM', 'VUE', 'PVMAX', 'PV', 'RM', 'MM', 'TOUR',
            'Fatigue', 'Concentration']
_BM_ITEM = re.compile(r'^\s*(?P<l>[^:]+?)\s*:\s*(?P<v>.+?)\s*$')
_BM_VAL = re.compile(r'^(?P<a>[+-]?\d+)(?:\\(?P<b>[+-]?\d+))?\s*(?P<u>%|min)?$')


# Caractéristiques où une hausse est un malus (tour plus long, fatigue)
BM_HAUSSE_MALUS = ('TOUR', 'Fatigue')


def bm_sum(bms, malus_only=False):
    """Total des effets d'une liste de BM, par caractéristique : [(libellé, texte)].
    « ATT : +0\\-5 » est physique \\ magique : les deux parts sont gardées et affichées
    (« ATT +0\\-5 ») ; une valeur seule (« REG : +3 ») est une valeur sans distinction."""
    totals = {}
    for b in bms:
        for item in (b.get('effets') or '').split('|'):
            m = _BM_ITEM.match(item)
            if not m:
                continue
            label = BM_LABELS.get(re.sub(r'[^a-z]', '', sg.flatten(m.group('l')).lower()))
            v = _BM_VAL.match(m.group('v').replace(' ', ''))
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
        if parts:
            res.append((label, ' '.join(parts) + (' ' + unit if unit else '')))
    return res


def bm_totals(row, malus_only=False):
    """(totaux actuels, totaux à la prochaine activation) des BM d'un membre de /sciz coterie :
    BM en cours de son dernier mail de DLA, plus ceux reçus depuis (décumul appliqué) ; à la
    prochaine activation, les BM à 0 tour tombent et les BM non encore actifs commencent."""
    bms = row.get('bms') or {}
    en_cours, a_venir, recus = bms.get('en_cours') or [], bms.get('a_venir') or [], row.get('recus') or []
    now = bm_sum(en_cours + recus, malus_only)
    nxt = bm_sum([b for b in en_cours if (b.get('tours') or 0) >= 1] + a_venir
                 + [b for b in recus if (b.get('tours') or 0) >= 2], malus_only)
    return now, nxt
