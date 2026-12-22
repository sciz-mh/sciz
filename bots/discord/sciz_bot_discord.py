#!/usr/bin/env python3
#coding: utf-8

# Bot Discord SCIZ
# Lancement : depuis ce dossier, avec PYTHONPATH=/sciz (voir README.md)

# IMPORTS
from modules.sql_helper import SqlHelper, unaccent
import modules.globals as sg
import time
from modules.requester import Requester
from modules.notifier import Notifier
import modules.troll_lookup as troll_lookup
import modules.mob_lookup as mob_lookup
import modules.calendrier as calendrier
import modules.recap as recap
from classes.coterie import Coterie
from classes.coterie_hook import Hook
from classes.event import Event
from classes.event_cdm import cdmEvent
from classes.event_aa import aaEvent
from classes.event_battle import battleEvent
from classes.event_tresor import tresorEvent
from classes.being import Being
from classes.being_mob import Mob
from classes.being_mob_private import MobPrivate
from classes.being_troll_private import TrollPrivate
from classes.being_mob_meta import MetaMob
from sqlalchemy import sql, asc, or_
import jwt

import sys, os, re, json, asyncio, codecs, datetime, traceback, concurrent.futures
import yaml
import requests
import discord
from discord import Game, Intents, app_commands

# CONSTS
DEFAULT_CHARSET = 'utf-8'
SCIZ_INTERVAL = 5                   # secondes entre deux tournées de notifications
EVENTS_MAX_AGE = datetime.timedelta(hours=24)
REFUS_MAX = 3600                    # secondes de refus continu avant de désinscrire un salon
CONF_FILE = 'sciz_discord.yaml'
CONF_SCIZ = '../../confs/sciz_main.yaml'
AUTOCOMPLETE_MAX = 25               # limite Discord des propositions d'auto-complétion
CONF_DISCORD_SECTION = 'discord'
CONF_DISCORD_TOKEN = 'token'
HOOK_TYPE = 'Discord'
ICONES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'icones')


# LOG
def log(*parts, err=False):
    prefix = '*** ' if err else ''
    print(prefix + datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), *parts,
          file=sys.stderr if err else sys.stdout, flush=True)


# BASE DE DONNÉES
# Tout l'accès base (et le code SCIZ qui l'utilise) passe par un unique thread dédié :
# la boucle asyncio de Discord n'est jamais bloquée, et le code SCIZ n'est jamais
# exécuté en parallèle. La session est remise à zéro après chaque tâche.
_db_executor = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix='sciz-db')

def _db_job(func, args):
    try:
        return func(*args)
    except Exception:
        try:
            sg.db.session.rollback()
        except Exception:
            log('rollback impossible', err=True)
            traceback.print_exc()
        raise
    finally:
        try:
            sg.db.session.remove()
        except Exception:
            traceback.print_exc()

async def run_db(func, *args):
    return await asyncio.get_running_loop().run_in_executor(_db_executor, _db_job, func, args)

# Auto-complétion : son propre thread (lectures seules, session propre au thread), pour ne pas attendre derrière
# les notifications ; Discord abandonne la réponse au bout de 3 s, donc une demande déjà périmée (l'utilisateur
# a continué de taper) n'est pas exécutée et une demande trop lente rend une liste vide.
_ac_executor = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix='sciz-ac')
AC_DELAI = 2.5

def _ac_job(func, args, deadline):
    return [] if time.monotonic() > deadline else _db_job(func, args)

async def run_ac(func, *args):
    try:
        return await asyncio.wait_for(asyncio.get_running_loop().run_in_executor(
            _ac_executor, _ac_job, func, args, time.monotonic() + AC_DELAI), AC_DELAI)
    except asyncio.TimeoutError:
        log('auto-complétion trop lente : %s %r' % (func.__name__, args), err=True)
        return []

def db_list_hook_ids():
    rows = sg.db.session.query(Hook.id).filter(Hook.channel_id != None, Hook.type == HOOK_TYPE).order_by(Hook.id).all()
    return [r[0] for r in rows]

# MISE EN FORME DES NOTIFICATIONS
COLOR_ATTAQUE = 0xc0392b   # un membre attaque
COLOR_DEFENSE = 0x2e86c1   # un membre est attaqué
COLOR_FICHE = 0x8c2f39     # CdM et AA, comme /sciz bestiaire et /sciz troll
# Couleur de la barre des autres notifications, par type d'événement
COLORS = {'moveEvent': 0x27ae60,      # déplacements
          'userEvent': 0x7f8c8d,      # DLA et divers
          'tresorEvent': 0xd4ac0d,    # trésors
          'champiEvent': 0x935116,    # champignons
          'followerEvent': 0x16a085,  # suivants
          'tpEvent': 0x8e44ad,        # portails
          'cpEvent': 0xd35400}        # pièges
COLOR_AUTRE = 0x95a5a6
COLOR_CALENDRIER = 0x8c2f39

CARAC_RE = re.compile(r'(?<![\w*])(?:(?:Dé )?(?:ATT|ESQ|DEG|REG|VUE|ARM|PV|PVMAX|PA|PX|PI|RM|MM|SR|RESI|REF|STAB|DESTAB|TOUR|SOIN|VIE|FAT|CONC|DURÉE|ZONE|LANCER|DLA(?= (?:[-+]|à )\d))\b)')   # DLA : seulement suivie d'une valeur, pas dans « DLA activée »

def notif_markdown(event, text):
    """Notification en Markdown Discord : noms des trõlls en gras, numéros (trõlls, monstres,
    trésors) en liens vers MountyHall. Seuls les identifiants connus de l'événement sont touchés."""
    mh = sg.conf[sg.CONF_MH_SECTION]
    links = {'troll': mh[sg.CONF_LINK_TROLL], 'mob': mh[sg.CONF_LINK_MOB], 'tresor': mh[sg.CONF_LINK_TRESOR]}
    beings = [('owner_id', 'owner_nom'), ('att_id', 'att_nom'), ('def_id', 'def_nom'), ('autre_id', 'autre_nom'),
              ('troll_id', 'troll_nom'), ('mob_id', 'mob_nom'), ('follower_id', 'follower_nom')]
    known = {}   # identifiant -> (genre, nom)
    for id_attr, nom_attr in beings:
        i = getattr(event, id_attr, None)
        if i is not None:
            kind = 'mob' if id_attr in ('mob_id', 'follower_id') or Being.is_mob(i) else 'troll'
            known.setdefault(int(i), (kind, getattr(event, nom_attr, None)))
    for c in getattr(event, 'cibles', None) or []:
        known.setdefault(c['id'], ('tresor' if isinstance(event, tresorEvent) else 'mob' if Being.is_mob(c['id']) else 'troll', c['nom']))
    for e in getattr(event, 'freres', None) or []:
        for i, nom in ((e.att_id, e.att_nom), (e.def_id, e.def_nom)):
            if i is not None:
                known.setdefault(i, ('mob' if Being.is_mob(i) else 'troll', nom))
    if getattr(event, 'tresor_id', None) is not None:
        known.setdefault(int(event.tresor_id), ('tresor', None))
    text = discord.utils.escape_markdown(text)
    for i, (kind, nom) in known.items():
        link = '([%s](<%s%s>))' % (i, links[kind], i)
        if kind == 'troll' and nom:
            nom_md = discord.utils.escape_markdown(nom)
            text = text.replace('%s (%s)' % (nom_md, i), '**%s** %s' % (nom_md, link))
        text = re.sub(r'(?<![\[\d])\(%s\)' % i, lambda m: link, text)
    # Noms des caractéristiques en gras (pas les valeurs, ni dans les CdM et AA)
    if not isinstance(event, (cdmEvent, aaEvent)):
        text = CARAC_RE.sub(lambda m: '**' + m.group(0) + '**', text)
    return text

def fiche_embed(md_head, text):
    """CdM et AA en fiche, comme /sciz bestiaire : 1re ligne en description, une caractéristique par champ."""
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    embed = discord.Embed(description=md_head[:4096], colour=COLOR_FICHE)
    px = re.search(r"\s*\(((?:[^()]* ; )?(?:PX [-+]?\d+(?: PA -?\d+)?|PA -?\d+))\)\s*$", lines[-1]) if lines else None
    if px:   # PA et PX ajoutés en fin de dernière ligne par le format
        lines[-1] = lines[-1][:px.start()]
        embed.set_footer(text=px.group(1))
    for line in lines[1:]:
        url = re.search(r'https?://\S+', line)
        if line.startswith('Blason') and url:
            embed.set_thumbnail(url=url.group(0))
            continue
        if ' : ' in line:
            label, value = line.split(' : ', 1)
        elif ' ' in line:
            label, value = line.split(' ', 1)   # « ATT 3-5D6 »
        else:
            embed.description += ' | ' + line   # « Monstre », famille…
            continue
        if len(embed.fields) < 25:
            embed.add_field(name=label[:256], value=value.strip()[:1024] or '-', inline=True)
    return embed

ICONES_VERSION = '_3'   # à augmenter quand les PNG changent : l'ancien emoji reste pour les anciens messages
EMOJIS = {}   # nom de l'icône -> emoji du compte du bot, rempli par load_emojis()

def emoji_name(icon):
    """« fight-icon.svg » -> « fight_icon », nom du PNG dans icones/, suivi de la version."""
    return os.path.splitext(icon)[0].replace('-', '_') + ICONES_VERSION

def notif_payload(event, text):
    """Carte colorée selon le type d'événement ; CdM et AA en fiche."""
    md = (''.join(EMOJIS.get(emoji_name(i), '') for i in event.icons()) + ' ' + notif_markdown(event, text)).lstrip()
    if isinstance(event, (cdmEvent, aaEvent)):
        return {'embed': fiche_embed(md.split('\n', 1)[0], text)}
    if isinstance(event, battleEvent):
        attaque = event.att_id is not None and event.att_id == event.owner_id
        color = COLOR_ATTAQUE if attaque else COLOR_DEFENSE
    else:
        color = COLORS.get(type(event).__name__, COLOR_AUTRE)
    if len(md) > 4096:   # effet de zone sur des dizaines de cibles : sans les liens, pour toutes les garder
        md = re.sub(r'\(\[(\d+)\]\(<[^>]*>\)\)', r'(\1)', md)
    return {'embed': discord.Embed(description=md[:4096], colour=color)}

def db_pending_events(hook_id):
    """Événements à envoyer pour un hook. Reprend Hook.trigger(), mais sans avancer
    last_event_id : il n'est avancé qu'après envoi (db_advance_hook). Le hook Discord
    n'a pas de push inverse (url vide dans la conf), il n'y a donc rien d'autre à faire."""
    hook = sg.db.session.get(Hook, hook_id)
    if hook is None or hook.channel_id is None or hook.type != HOOK_TYPE or hook.jwt is None:
        return None
    info = {'hook_id': hook.id, 'coterie_id': hook.coterie_id, 'channel_id': hook.channel_id,
            'last_event_id': hook.last_event_id or 0, 'coterie': True, 'events': []}
    coterie = sg.db.session.get(Coterie, hook.coterie_id)
    if coterie is None:
        info['coterie'] = False
        return info
    users_id = coterie.members_list_sharing(None, None, True, None)
    users_id_propagation = set(coterie.members_list_sharing(None, None, True, True))
    events = sg.db.session.query(Event).filter(
        Event.owner_id.in_(users_id),
        Event.id > info['last_event_id'],
        datetime.datetime.now() - Event.time < EVENTS_MAX_AGE
    ).order_by(asc(Event.time)).all()
    partages = {p.user_id: p for p in coterie.partages_actifs or []}
    for event in events:
        if event.owner_id in users_id_propagation:
            text = sg.no.stringify(event, sg.no.format_for(hook.type), membres=users_id)
            if coterie.masque(event, text, hook.id, partages=partages):
                info['events'].append({'id': event.id, 'message': None, 'skip': True})
                continue
            info['events'].append({'id': event.id, 'message': text, 'payload': notif_payload(event, text) if text and text.strip() else None, 'skip': False})
        else:
            # pas de propagation vers les hooks pour ce membre : consommé sans envoi (comme trigger())
            info['events'].append({'id': event.id, 'message': None, 'skip': True})
    return info

def db_advance_hook(hook_id, last_event_id):
    res = sg.db.session.execute(
        sql.text("update hook set last_event_id=:l where id=:h and (last_event_id is null or last_event_id < :l)"),
        {'l': last_event_id, 'h': hook_id})
    sg.db.session.commit()
    return res.rowcount

def db_register(hook_id, token, channel_id):
    # Le jeton doit être exactement celui du hook : un jeton de connexion joueur (même secret,
    # identity = id du joueur) ou un jeton révoqué par « Renouveler » est refusé.
    # Renvoie aussi le salon que celui-ci remplace, à prévenir : une coterie n'en a qu'un.
    REFUS.pop(str(channel_id), None)
    ancien = sg.db.session.execute(
        sql.text("select channel_id from hook where id=:h for update"), {'h': hook_id}).scalar()
    res = sg.db.session.execute(
        sql.text("update hook set channel_id=:c where id=:h and type=:t and jwt=:j"),
        {'c': str(channel_id), 'h': hook_id, 't': HOOK_TYPE, 'j': token})
    sg.db.session.commit()
    if res.rowcount == 0:
        return 0, None, None
    hook = sg.db.session.get(Hook, hook_id)
    return (res.rowcount, hook.coterie.nom if hook is not None and hook.coterie is not None else None,
            ancien if ancien != str(channel_id) else None)

def db_unregister(channel_id):
    res = sg.db.session.execute(
        sql.text("update hook set channel_id=null where channel_id=:c and type=:t"),
        {'c': str(channel_id), 't': HOOK_TYPE})
    sg.db.session.commit()
    return res.rowcount

def db_search_mobs(text):
    """Monstres « Nom [Âge] » connus du bestiaire. Même recherche que /api/mobs :
    chaque mot doit apparaître dans le nom ou l'âge."""
    words = [w for w in (sg.flatten(p) for p in re.split(r'\W+', text or '')) if w]
    if not words:
        return []
    query = sg.db.session.query(cdmEvent.mob_nom, cdmEvent.mob_age)
    for w in words:
        query = query.filter(or_(unaccent(cdmEvent.mob_nom).ilike('%' + w + '%'), unaccent(cdmEvent.mob_age).ilike('%' + w + '%')))
    rows = query.group_by(cdmEvent.mob_nom, cdmEvent.mob_age).all()
    first = words[0]
    # Les noms qui commencent par le premier mot d'abord, puis ordre alphabétique
    rows.sort(key=lambda r: (not sg.flatten(r[0]).startswith(first), r[0].lower(), r[1].lower()))
    return [nom + ' [' + age + ']' for nom, age in rows]

def db_bestiaire(nom, age):
    return sg.req.bestiaire(nom, age)

def db_channel_coteries(channel_id):
    """Coteries associées à ce salon (plusieurs coteries peuvent partager un salon)."""
    hooks = sg.db.session.query(Hook).filter(Hook.channel_id == str(channel_id), Hook.type == HOOK_TYPE).order_by(Hook.id).all()
    return [h.coterie for h in hooks if h.coterie is not None]

def db_search_trolls(text):
    return troll_lookup.search_trolls(text, AUTOCOMPLETE_MAX)

def db_troll_fiche(channel_id, troll_id):
    """(texte, blason, lien) de la fiche, ou None si aucune coterie du salon ne connaît ce trõll ;
    False si le salon n'est associé à aucune coterie."""
    coteries = db_channel_coteries(channel_id)
    if not coteries:
        return False
    for coterie in coteries:
        text, troll, capas, sources = troll_lookup.troll_fiche(coterie, troll_id)
        if text:
            return text, (troll.blason_uri or None), troll.link, capas, sources
    return None

LAST_EVENTS_DAYS = 90
FILTRE_LOT, FILTRE_MAX = 300, 3000   # /sciz event avec un filtre de texte : candidats lus par paquet, et en tout

def being_events_sql(being_id):
    """Événements des membres (:o) depuis :t où figure ce trõll ou ce monstre (:b), du plus récent au plus ancien (:n, :d)."""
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

def db_recap(channel_id, being_id):
    """Bilan des PV pour /sciz recap (dict), None si personne de la coterie ne le connaît ; False sans coterie."""
    s = sg.db.session
    hooks = [h for h in s.query(Hook).filter(Hook.channel_id == str(channel_id), Hook.type == HOOK_TYPE).order_by(Hook.id).all() if h.coterie is not None]
    if not hooks:
        return False
    being = s.get(Being, being_id)
    if being is None:
        return None
    now = datetime.datetime.now()
    debut = now - datetime.timedelta(days=recap.JOURS)
    mob = Being.is_mob(being_id)
    for hook in hooks:
        coterie = hook.coterie
        members = coterie.members_list_sharing(None, None, True, True)
        if not members:
            continue
        partages = {p.user_id: p for p in coterie.partages_actifs or []}
        ids = [r[0] for r in s.execute(sql.text(being_events_sql(being_id)), {'b': being_id, 'o': members, 't': debut, 'n': RECAP_MAX, 'd': 0})]
        events = []
        for e in s.query(Event).filter(Event.id.in_(ids)).all() if ids else []:
            text = sg.no.stringify(e, sg.no.format_for(HOOK_TYPE), regroupe=not e.ligne_seule(being_id), membres=members)
            if text and text.strip() and not coterie.masque(e, text, hook.id, partages=partages, being_id=being_id):
                events.append(e)
        # Un même coup arrive dans le mail de chaque membre impliqué : une seule fois, de préférence celui de la cible (PV exacts)
        uniques = {}
        for e in sorted(events, key=lambda e: e.owner_id != being_id):
            uniques.setdefault((e.time, type(e).__name__, (getattr(e, 'type', None) or '').strip(), recap.sans_article(getattr(e, 'att_nom', None)), getattr(e, 'def_id', None)), e)
        events = sorted(uniques.values(), key=lambda e: (e.time, e.id))
        events_m, vue = mob_lookup._members(coterie)
        r = {'nom': being.nom_complet if mob else '%s (%d)' % (being.nom, being_id), 'lien': being.link, 'pv_max': None, 'reg': None, 'tour': None, 'membre': None}
        if mob:
            f = mob_lookup.mob_fiche(coterie, being_id) or {}
            r['pv_max'], r['reg'], r['tour'] = (recap.paire(f.get(k)) for k in ('pdv', 'reg', 'tour'))
            if r['pv_max'] is None or r['reg'] is None or r['tour'] is None:   # sans CdM de la coterie : bestiaire (même nom et même âge)
                pm, n, _ = sg.req.bestiaire_mob(being.nom, being.age)
                if n:
                    r['bestiaire'] = True
                    for k, a in (('pv_max', 'pdv'), ('reg', 'reg'), ('tour', 'tour')):
                        r[k] = r[k] or recap.paire((getattr(pm, a + '_min'), getattr(pm, a + '_max')))
            rows = s.query(MobPrivate.last_seen_at, MobPrivate.pos_x, MobPrivate.pos_y, MobPrivate.pos_n).filter(
                MobPrivate.mob_id == being_id, MobPrivate.viewer_id.in_(vue), MobPrivate.last_seen_by == MobPrivate.viewer_id,
                MobPrivate.last_seen_at >= debut, MobPrivate.pos_x != None).all() if vue else []
        else:
            statut = next((x for x in troll_lookup.coterie_status(coterie)[0] if x['id'] == being_id), None)
            if statut is not None:
                lignes, _ = pv_lines([statut], now)
                r['membre'] = lignes[0] if lignes else '**PV** %s/%s, au maximum' % (statut['pdv'], statut['pdv_max'])
                if statut['pdv_max']:
                    r['pv_max'] = (statut['pdv_max'], statut['pdv_max'])
            aa = None if statut is not None else next((e for e in reversed(events) if isinstance(e, aaEvent) and e.troll_id == being_id), None)
            if aa is not None:
                r['pv_max'], r['reg'] = recap.paire((aa.base_pdv_min, aa.base_pdv_max)), recap.paire((aa.base_reg_min, aa.base_reg_max))
            r['tour'] = None if statut is not None else recap.TOUR_TROLL
            rows = s.query(TrollPrivate.last_seen_at, TrollPrivate.pos_x, TrollPrivate.pos_y, TrollPrivate.pos_n).filter(
                TrollPrivate.troll_id == being_id, TrollPrivate.viewer_id.in_(vue), TrollPrivate.last_seen_by == TrollPrivate.viewer_id,
                TrollPrivate.last_seen_at >= debut, TrollPrivate.pos_x != None).all() if vue else []
        fs = recap.faits(being_id, events, [(t, (x, y, n)) for t, x, y, n in rows], debut)
        if not fs and r['membre'] is None:
            continue
        r['lignes'], r['etat'] = recap.estime(fs, r['pv_max'], r['reg'], r['tour'], now)
        r['mort'] = getattr(being, 'mort', False)
        return r
    return None

def db_last_events(channel_id, being_id, n, filtre=None):
    """Les n derniers événements (Markdown, du plus récent au plus ancien) où figure ce trõll ou ce monstre,
    sur LAST_EVENTS_DAYS jours ; avec un filtre, seulement ceux dont le texte contient chacun de ses mots. Mêmes règles que les notifications : membres qui diffusent vers les
    intégrations, filtres de partage appliqués."""
    s = sg.db.session
    since = datetime.datetime.now() - datetime.timedelta(days=LAST_EVENTS_DAYS)
    query = being_events_sql(being_id)
    mots = [w for w in (sg.flatten(p) for p in re.split(r'\W+', filtre or '')) if w]
    found = {}
    hooks = s.query(Hook).filter(Hook.channel_id == str(channel_id), Hook.type == HOOK_TYPE).order_by(Hook.id).all()
    for hook in hooks:
        coterie = hook.coterie
        members = coterie.members_list_sharing(None, None, True, True) if coterie is not None else []
        if not members:
            continue
        partages = {p.user_id: p for p in coterie.partages_actifs or []}
        # Marge : des événements peuvent être masqués par les filtres. Avec un filtre de texte, par paquets
        # jusqu'à en avoir n qui le contiennent (shortcut: FILTRE_MAX candidats au plus, environ 10 s).
        lot, debut, trouves = (FILTRE_LOT if mots else 3 * n), 0, 0
        while True:
            ids = [r[0] for r in s.execute(sql.text(query), {'b': being_id, 'o': members, 't': since, 'n': lot, 'd': debut})]
            for event in s.query(Event).filter(Event.id.in_(ids)).all() if ids else []:
                # La cible d'un effet de zone : sa ligne à elle, pas la liste de toutes les cibles
                text = sg.no.stringify(event, sg.no.format_for(HOOK_TYPE), regroupe=not event.ligne_seule(being_id), membres=members)
                if text and text.strip() and not coterie.masque(event, text, hook.id, partages=partages, being_id=being_id):
                    # CdM et AA : la première ligne suffit ici, la fiche est déjà au-dessus
                    line = text.strip().split('\n', 1)[0] if isinstance(event, (cdmEvent, aaEvent)) or getattr(event, 'cibles', None) else ' '.join(text.split())
                    if mots and not all(w in sg.flatten(line) for w in mots):
                        continue
                    found[event.id] = (event.time, event.id, notif_markdown(event, line))
                    trouves += 1
            debut += lot
            if not mots or trouves >= n or len(ids) < lot or debut >= FILTRE_MAX:
                break
    return [md for _, _, md in sorted(found.values(), reverse=True)[:n]]

def last_events_embed(lines, titre='Derniers événements', vide=None):
    """Derniers événements sous la fiche. Liste trop longue : sans les liens d'abord, puis les plus
    anciens sont laissés de côté."""
    if sum(len(l) + 3 for l in lines) > 3500:
        lines = [re.sub(r'\(\[(\d+)\]\(<[^>]*>\)\)', r'(\1)', l) for l in lines]
    out, size = [], 0
    for line in lines:
        line = '- ' + line
        if size + len(line) + 1 > 3500:   # 6000 caractères au plus pour tout le message, fiche comprise
            break
        out.append(line)
        size += len(line) + 1
    return discord.Embed(title=titre, description='\n'.join(out) or vide or 'Aucun sur les %d derniers jours.' % LAST_EVENTS_DAYS, colour=COLOR_AUTRE)

async def send_fiche(interaction, embed, being_id, n):
    """Envoie la fiche, suivie des n derniers événements. Leur échec n'empêche pas la fiche."""
    embeds = [embed]
    if n:
        try:
            embeds.append(last_events_embed(await run_db(db_last_events, interaction.channel_id, being_id, n)))
        except Exception:
            log('exception dans les derniers événements de ' + str(being_id), err=True)
            traceback.print_exc()
    await interaction.followup.send(embeds=embeds)

def db_event_choices(channel_id, text):
    """Propositions pour /sciz event : trõlls et monstres des derniers événements de la coterie, du plus récent au
    plus ancien, filtrés par le texte tapé ; puis les autres trõlls (et un monstre au numéro complet) qui correspondent."""
    seen, out = set(), []
    def ajoute(rows):
        for r in rows:
            if r[0] not in seen:
                seen.add(r[0]); out.append(r[:3] if Being.is_mob(r[0]) else (r[0], r[1], None))
    words = [w for w in (sg.flatten(p) for p in re.split(r'\W+', text or '')) if w]
    for c in db_channel_coteries(channel_id):
        rows = mob_lookup.recent_beings(c, 1000 if text else AUTOCOMPLETE_MAX)
        if text.isdigit():
            rows = [r for r in rows if str(r[0]).startswith(text)]
        elif words:
            rows = [r for r in rows if all(w in sg.flatten((r[1] or '') + ' ' + (r[2] or '')) for w in words)]
        ajoute(rows)
        if text:
            ajoute(mob_lookup.search_mobs(c, text, AUTOCOMPLETE_MAX))
    if text and len(out) < AUTOCOMPLETE_MAX:
        ajoute(troll_lookup.search_trolls(text, AUTOCOMPLETE_MAX))
    return out[:AUTOCOMPLETE_MAX]

def db_events(channel_id, being_id, n, filtre):
    """(nom, lignes) pour /sciz event, False si le salon n'est associé à aucune coterie"""
    if not db_channel_coteries(channel_id):
        return False
    being = sg.db.session.get(Being, being_id)
    return (being.nom if being is not None and being.nom else 'n° %d' % being_id), db_last_events(channel_id, being_id, n, filtre)

def db_mob_choices(channel_id, text):
    """Propositions pour /sciz mob : derniers monstres de la coterie si rien n'est tapé, sinon recherche."""
    coteries = db_channel_coteries(channel_id)
    if not coteries:
        return []
    seen, out = set(), []
    for c in coteries:
        for r in (mob_lookup.search_mobs(c, text, AUTOCOMPLETE_MAX) if text else mob_lookup.recent_mobs(c, AUTOCOMPLETE_MAX)):
            if r[0] not in seen:
                seen.add(r[0]); out.append(r)
    return out[:AUTOCOMPLETE_MAX]

def db_mob_fiche(channel_id, mob_id):
    """Fiche du monstre (dict) d'après la première coterie du salon qui le connaît, None sinon ;
    False si le salon n'est associé à aucune coterie."""
    coteries = db_channel_coteries(channel_id)
    if not coteries:
        return False
    for c in coteries:
        f = mob_lookup.mob_fiche(c, mob_id)
        if f:
            if f['pos']:
                t = sg.db.session.get(Being, f['pos'][4])
                f['vu_par'] = t.nom if t is not None else None
            f['blason'] = f['mob'].blason_uri
            f['titre'], f['lien'] = f['mob'].nom_complet, f['mob'].link
            return f
    return None

def db_coterie_status(channel_id):
    """[(nom de la coterie, lignes, membres sans profil partagé)] pour les coteries du salon ;
    False si le salon n'est associé à aucune coterie."""
    coteries = db_channel_coteries(channel_id)
    if not coteries:
        return False
    return [(c.nom,) + troll_lookup.coterie_status(c) for c in coteries]

# DISCORD
async def resolve_channel(channel_id):
    """Renvoie (canal, None) ou (None, 'permanent' | 'transient')."""
    try:
        cid = int(channel_id)
    except (TypeError, ValueError):
        return None, 'permanent'
    channel = bot.get_channel(cid)
    if channel is not None:
        return channel, None
    try:
        return await bot.fetch_channel(cid), None
    except (discord.NotFound, discord.Forbidden):
        return None, 'permanent'
    except discord.HTTPException:
        return None, 'transient'

def contiguous_last_id(events, processed_ids, current_last):
    """Plus grand id L tel que tous les événements du lot d'id <= L ont été traités.
    Les événements sont triés par date, pas par id : avancer au max des ids envoyés
    pourrait sauter un événement d'id inférieur non encore envoyé."""
    last = current_last
    for eid in sorted(e['id'] for e in events):
        if eid not in processed_ids:
            break
        last = eid
    return last

REFUS = {}   # salon -> heure du premier refus (salon supprimé, bot retiré ou sans droit d'écriture)

async def refus_salon(channel_id):
    """Désinscrit le salon si Discord le refuse depuis REFUS_MAX, sans envoi réussi entre-temps :
    un incident Discord ou des droits retirés quelques minutes ne suffisent pas."""
    if time.monotonic() - REFUS.setdefault(channel_id, time.monotonic()) >= REFUS_MAX:
        log('salon inaccessible depuis trop longtemps, désinscription automatique : ' + str(channel_id))
        await do_unregister(channel_id)
        REFUS.pop(channel_id, None)

async def process_hook(hook_id):
    info = await run_db(db_pending_events, hook_id)
    if info is None:
        return
    if not info['coterie']:
        log('pas de coterie pour coterie_id=' + str(info['coterie_id']))
        return
    events = info['events']
    if not events:
        return
    tag = 'coterie ' + str(info['coterie_id']) + ', channel_id=' + str(info['channel_id'])
    processed = set(e['id'] for e in events if e['skip'])
    to_send = [e for e in events if not e['skip']]

    channel, problem = (None, None)
    if to_send:
        channel, problem = await resolve_channel(info['channel_id'])
    if problem == 'transient':
        log('canal momentanément inaccessible, nouvel essai au prochain tour : ' + tag)
        to_send = []
    elif problem == 'permanent':
        # canal supprimé ou bot retiré du serveur : on consomme pour ne pas recalculer le lot indéfiniment
        log('canal introuvable ou inaccessible, ' + str(len(to_send)) + ' message(s) abandonné(s) : ' + tag)
        processed.update(e['id'] for e in to_send)
        to_send = []
        await refus_salon(info['channel_id'])

    n_sent = n_empty = n_none = 0
    for event in to_send:
        message = event['message']
        try:
            if message is None:
                n_none += 1
            elif message.strip() == '':
                n_empty += 1
            else:
                payload = event['payload']
                await channel.send(embed=payload['embed'])
                n_sent += 1
                REFUS.pop(info['channel_id'], None)
            processed.add(event['id'])
        except (discord.NotFound, discord.Forbidden) as e:
            log('envoi refusé par Discord (' + str(e) + '), messages restants abandonnés : ' + tag)
            processed.update(e2['id'] for e2 in to_send)
            await refus_salon(info['channel_id'])
            break
        except discord.HTTPException as e:
            log('échec d\'envoi (' + str(e) + '), nouvel essai au prochain tour : ' + tag, err=True)
            break

    new_last = contiguous_last_id(events, processed, info['last_event_id'])
    if new_last > info['last_event_id']:
        await run_db(db_advance_hook, hook_id, new_last)
    if to_send:
        msg = tag.split(',')[0] + ', ' + str(len(to_send)) + ' messages, ' + str(n_sent) + ' envoye(s)'
        if n_none:
            msg += ', ' + str(n_none) + ' None'
        if n_empty:
            msg += ', ' + str(n_empty) + ' Empty'
        log(msg)

async def load_emojis():
    """Ajoute au compte du bot les icônes qui lui manquent. En cas d'échec, les notifications partent sans icône."""
    try:
        EMOJIS.update((e.name, str(e)) for e in await bot.fetch_application_emojis())
        for f in sorted(os.listdir(ICONES_DIR)):
            name = emoji_name(f)
            if f.endswith('.png') and name not in EMOJIS:
                with open(os.path.join(ICONES_DIR, f), 'rb') as png:
                    EMOJIS[name] = str(await bot.create_application_emoji(name=name, image=png.read()))
        log(str(sum(n.endswith(ICONES_VERSION) for n in EMOJIS)) + ' icônes prêtes')
    except Exception:
        log('exception au chargement des icônes', err=True)
        traceback.print_exc()

async def sciz_fetch_events(interval):
    log('waiting for bot ready...')
    await bot.wait_until_ready()
    log('got bot ready...')
    emojis_task = asyncio.create_task(load_emojis())   # en parallèle : le premier envoi peut être ralenti par Discord
    while True:
        try:
            hook_ids = await run_db(db_list_hook_ids)
        except Exception:
            log('exception à la lecture des hooks', err=True)
            traceback.print_exc()
            hook_ids = []
        for hook_id in hook_ids:
            try:
                await process_hook(hook_id)
            except Exception:
                log('exception pour le hook ' + str(hook_id), err=True)
                traceback.print_exc()
        await asyncio.sleep(interval)

# CALENDRIER : à minuit, un message par jour particulier, une fois par salon (noté dans tmp/, hors git)
CALENDRIER_FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tmp', 'calendrier.json')

def db_salons_calendrier():
    rows = sg.db.session.query(Hook.channel_id, Coterie).join(Coterie, Coterie.id == Hook.coterie_id).filter(
        Hook.channel_id != None, Hook.type == HOOK_TYPE, Hook.jwt != None).order_by(Hook.id).all()
    return list(dict.fromkeys(c for c, coterie in rows if coterie.message_actif('calendrier')))

def salons_envoyes(jour):
    try:
        with open(CALENDRIER_FICHIER) as f:
            d = json.load(f)
        return set(d['salons']) if d.get('jour') == jour else set()
    except (OSError, ValueError, KeyError, TypeError):
        return set()

def note_envoyes(jour, salons):
    with open(CALENDRIER_FICHIER + '.tmp', 'w') as f:
        json.dump({'jour': jour, 'salons': sorted(salons)}, f)
    os.replace(CALENDRIER_FICHIER + '.tmp', CALENDRIER_FICHIER)

def db_miaou_calendrier():
    rows = sg.db.session.query(Hook.id, Hook.jwt, Coterie).join(Coterie, Coterie.id == Hook.coterie_id).filter(
        Hook.type == 'Miaou', Hook.jwt != None).order_by(Hook.id).all()
    return [('miaou:%d' % i, jwt) for i, jwt, coterie in rows if coterie.message_actif('calendrier')]

def pousse_miaou(jwt, texte):
    """Comme Hook.trigger : Miaou retrouve la salle par le jeton du hook."""
    url = ((sg.conf.get(sg.CONF_HOOK_SECTION) or {}).get('Miaou') or {}).get(sg.CONF_HOOK_URL)
    if url:
        requests.post(url, headers={'Authorization': jwt}, data={'events': json.dumps([{'id': 0, 'message': texte}])}, timeout=15).raise_for_status()

async def envoie_calendrier():
    today = datetime.date.today()   # le serveur est à l'heure de Paris
    msg = calendrier.message_du_jour(today)
    if msg is None:
        return
    jour = today.isoformat()
    envoyes = salons_envoyes(jour)
    salons = [c for c in await run_db(db_salons_calendrier) if c not in envoyes]
    miaou = [(k, jwt) for k, jwt in await run_db(db_miaou_calendrier) if k not in envoyes]
    if not salons and not miaou:
        return
    icone, texte = msg
    # shortcut: juste après un redémarrage les icônes peuvent ne pas être prêtes, le message part alors sans
    embed = discord.Embed(description=(EMOJIS.get(emoji_name('jour-' + icone + '.png'), '') + ' ' + texte).strip(), colour=COLOR_CALENDRIER)
    n = 0
    for c in salons:
        channel, problem = await resolve_channel(c)
        if problem == 'transient':
            continue
        if channel is not None:
            try:
                await channel.send(embed=embed)
                n += 1
            except (discord.NotFound, discord.Forbidden):
                pass   # salon fermé à SCIZ : on n'insiste pas aujourd'hui
            except discord.HTTPException:
                continue   # nouvel essai à la prochaine minute
        envoyes.add(c)
        note_envoyes(jour, envoyes)
    m = 0
    for k, jwt in miaou:
        try:
            await asyncio.to_thread(pousse_miaou, jwt, texte)
            m += 1
        except requests.RequestException:
            break   # Miaou injoignable : on reprend à la prochaine minute
        envoyes.add(k)
        note_envoyes(jour, envoyes)
    log('calendrier : ' + texte + ' (' + str(n) + ' salon(s) Discord, ' + str(m) + ' Miaou)')

async def sciz_calendrier():
    await bot.wait_until_ready()
    while True:
        try:
            await envoie_calendrier()
        except Exception:
            log('exception sur le message du calendrier', err=True)
            traceback.print_exc()
        await asyncio.sleep(60)

def _on_fetch_task_done(task):
    # Ne devrait jamais arriver : sans notifications le bot n'a plus d'intérêt,
    # on quitte pour que supervisor le relance.
    if task.cancelled():
        return
    log('la tâche de notifications s\'est arrêtée (' + repr(task.exception()) + '), arrêt du bot', err=True)
    os._exit(1)


# COMMANDES

MSG_REGISTER_BAD = "Échec à l'enregistrement : jeton non reconnu. Copiez le jeton Discord depuis sciz.fr > Coteries > Intégrations."
MSG_REGISTER_ERR = "Erreur à l'enregistrement du Hook, réessayez plus tard."

async def previent_ancien_salon(ancien, nom, salon, serveur, auteur):
    """Annonce dans l'ancien salon que les notifications de la coterie sont parties ailleurs, et par qui."""
    canal, _ = await resolve_channel(ancien)
    if canal is None:
        return log('ancien salon inaccessible, changement non annoncé : ' + str(ancien))
    propre = lambda t: discord.utils.escape_markdown(str(t))
    vers = salon.mention if serveur is not None and getattr(canal, 'guild', None) == serveur else \
        '« ' + propre(getattr(salon, 'name', None) or salon.id) + ' »' + (' du serveur « ' + propre(serveur.name) + ' »' if serveur is not None else ", sur un autre serveur")
    try:
        await canal.send('⚠️ Les notifications de **' + propre(nom) + "** n'arrivent plus ici : " + propre(auteur.display_name) + ' (' + propre(auteur.name) + ') les a déplacées vers le salon ' + vers + '.\n'
                         'Pour les remettre dans ce salon, tapez ici `/sciz register` avec le jeton Discord de la coterie (sciz.fr > Coteries > Intégrations).',
                         allowed_mentions=discord.AllowedMentions.none())
    except discord.HTTPException as e:
        log("changement non annoncé dans l'ancien salon " + str(ancien) + ' : ' + str(e))

async def do_register(channel_id, token):
    """Renvoie (succès, message, nom de la coterie, ancien salon à prévenir)."""
    token = (token or '').strip()
    try:
        payload = jwt.decode(token, sg.conf[sg.CONF_WEB_SECTION][sg.CONF_WEB_SECRET],
                             algorithms=['HS256'], options={'verify_sub': False})
        hook_id = int(payload['identity'])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        log('register : code invalide, canal ' + str(channel_id))
        return False, MSG_REGISTER_BAD, None, None
    try:
        n, coterie_nom, ancien = await run_db(db_register, hook_id, token, channel_id)
    except Exception:
        log('exception sur register, canal ' + str(channel_id), err=True)
        traceback.print_exc()
        return False, MSG_REGISTER_ERR, None, None
    if n == 0:
        log("échec à l'enregistrement du hook (jeton non reconnu), canal " + str(channel_id))
        return False, MSG_REGISTER_BAD, None, None
    # Jamais l'auteur dans le journal : la page Informations promet de ne rien garder des utilisateurs Discord
    log('Hook enregistré pour le canal ' + str(channel_id) + ', hook.id=' + str(hook_id) + (', ancien salon ' + ancien if ancien else ''))
    return True, 'Hook enregistré pour le canal', coterie_nom, ancien

async def do_unregister(channel_id):
    try:
        n = await run_db(db_unregister, channel_id)
    except Exception:
        log('exception sur unregister, canal ' + str(channel_id), err=True)
        traceback.print_exc()
        return 'Erreur à la suppression du Hook'
    if n > 0:
        log('suppression channel ' + str(channel_id))
        return 'Hook supprimé pour ce canal' if n == 1 else str(n) + ' hooks supprimés pour ce canal'
    log('échec à la suppression du hook (aucun hook), canal ' + str(channel_id))
    return 'Échec à la suppression du Hook (inexistant ?)'

# COMMANDES /
sciz_group = app_commands.Group(name='sciz', description='SCIZ : notifications et bestiaire MountyHall', guild_only=True)

@sciz_group.command(name='register', description='Associer ce salon à une coterie SCIZ')
@app_commands.describe(jeton='Jeton Discord de la coterie (sciz.fr > Coteries > Intégrations)')
async def slash_register(interaction: discord.Interaction, jeton: str):
    # Réponse visible seulement par l'auteur : le jeton n'apparaît jamais dans le salon
    await interaction.response.defer(ephemeral=True, thinking=True)
    ok, message, coterie_nom, ancien = await do_register(interaction.channel_id, jeton)
    if not ok:
        await interaction.followup.send(message, ephemeral=True)
        return
    nom = coterie_nom or 'la coterie'
    if ancien:
        await previent_ancien_salon(ancien, nom, interaction.channel, interaction.guild, interaction.user)
    # Message public : annonce au salon, et vérifie que le bot peut y écrire
    try:
        await interaction.channel.send('Ce salon reçoit maintenant les notifications de **' + nom + '**.')
    except discord.HTTPException:
        await interaction.followup.send('Hook enregistré pour **' + nom + "**, mais SCIZ n'a pas le droit d'écrire dans ce salon : "
                                        "donnez-lui les permissions « Voir le salon » et « Envoyer des messages ».", ephemeral=True)
        return
    await interaction.followup.send('Hook enregistré pour **' + nom + '**.', ephemeral=True)

@sciz_group.command(name='mundidey', description='Date du prochain Mundidey et jours restants')
async def slash_mundidey(interaction: discord.Interaction):
    jour = calendrier.prochain_mundidey(datetime.date.today())[1]
    icone = EMOJIS.get(emoji_name('jour-' + ('cycle' if jour == 0 else 'mundidey') + '.png'), '')
    texte = (icone + ' ' + calendrier.texte_prochain_mundidey(datetime.date.today())).strip()
    await interaction.response.send_message(embed=discord.Embed(description=texte, colour=COLOR_CALENDRIER))

@sciz_group.command(name='unregister', description='Ne plus recevoir les notifications SCIZ dans ce salon')
@app_commands.checks.has_permissions(manage_channels=True)
async def slash_unregister(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)
    await interaction.followup.send(await do_unregister(interaction.channel_id))

def parse_mob(value):
    """« Nom [Âge] » -> (nom, âge), sinon None."""
    m = re.match(r'^\s*(.+?)\s*\[([^\]]+)\]\s*$', value or '')
    return (m.group(1), m.group(2)) if m else None

def format_capacite(text):
    """Capacité spéciale -> texte lisible sur plusieurs lignes. Deux formats :
    « Spores ; Esquive | Vue ; 2T ; De zone » (ancien) et
    « Spores : Esquive, Vue | 2 tours | de zone » (actuel). Durée et portée facultatives."""
    text = text.strip()
    if ';' in text:
        parts = [p.strip() for p in text.split(';')]
        nom = parts[0]
        effets = [e.strip() for e in parts[1].split('|') if e.strip()] if len(parts) > 1 else []
        rest, tour_re = parts[2:], r'^(\d+)\s*T$'
    else:
        head, *rest = [p.strip() for p in text.split(' | ')]
        nom, _, eff = head.partition(' : ')
        effets = [e.strip() for e in eff.split(',') if e.strip()]
        tour_re = r'^(\d+)\s*tours?$'
    if not nom:
        return text
    lines = ['**' + nom + '**']
    if effets:
        lines.append('Affecte : ' + ', '.join(effets))
    meta = []
    for p in rest:
        m = re.match(tour_re, p, re.IGNORECASE)
        if m:
            n = int(m.group(1))
            meta.append('Durée : ' + str(n) + (' tours' if n > 1 else ' tour'))
        elif p:
            meta.append('Portée : ' + p[0].upper() + p[1:])
    if meta:
        lines.append(' | '.join(meta))
    return '\n'.join(lines)

def bestiaire_embed(text):
    """Met en forme la fiche texte du bestiaire (une ligne « Libellé : valeur » par caractéristique)."""
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    title = lines.pop(0) if lines else 'Bestiaire'
    embed = discord.Embed(title=title[:256], colour=0x8c2f39)
    for line in lines:
        if line.startswith('Basé sur'):
            embed.set_footer(text=line)
        elif line.startswith('Blason :'):
            url = line.split(':', 1)[1].strip()
            if url.startswith('http'):
                embed.set_thumbnail(url=url)
        elif ' : ' in line:
            label, value = line.split(' : ', 1)
            if label.lower().startswith('capacit'):
                embed.add_field(name=label[:256], value=format_capacite(value)[:1024] or '-', inline=False)
            else:
                embed.add_field(name=label[:256], value=value[:1024] or '-', inline=len(value) < 40)
        else:
            parts = line.split(' ', 1)   # « Niveau 21-23 »
            embed.add_field(name=parts[0][:256], value=(parts[1] if len(parts) > 1 else '-')[:1024], inline=True)
        if len(embed.fields) >= 25:
            break
    return embed

async def autocomplete_monstre(interaction: discord.Interaction, current: str):
    if len(current.strip()) < 2:
        return []
    try:
        names = await run_ac(db_search_mobs, current)
    except Exception:
        log('exception dans l\'auto-complétion du bestiaire', err=True)
        traceback.print_exc()
        return []
    return [app_commands.Choice(name=n[:100], value=n[:100]) for n in names[:AUTOCOMPLETE_MAX]]

@sciz_group.command(name='bestiaire', description='Fiche consolidée d\'un monstre, à partir des CdM partagées')
@app_commands.describe(monstre='Commencez à taper le nom, puis choisissez dans la liste')
@app_commands.autocomplete(monstre=autocomplete_monstre)
async def slash_bestiaire(interaction: discord.Interaction, monstre: str):
    await interaction.response.defer(thinking=True)
    mob = parse_mob(monstre)
    if mob is None:
        # Texte tapé sans choisir dans la liste : on accepte s'il ne désigne qu'un monstre
        names = await run_db(db_search_mobs, monstre)
        if len(names) == 1:
            mob = parse_mob(names[0])
        else:
            await interaction.followup.send('Monstre introuvable : commencez à taper son nom et choisissez-le dans la liste.'
                                            if not names else 'Plusieurs monstres correspondent : choisissez-le dans la liste.', ephemeral=True)
            return
    try:
        text = await run_db(db_bestiaire, *mob)
    except Exception:
        log('exception dans le bestiaire pour ' + monstre, err=True)
        traceback.print_exc()
        await interaction.followup.send('Erreur à la lecture du bestiaire.', ephemeral=True)
        return
    log('command PROCESSED from discord /sciz bestiaire ' + monstre)
    if 'Basé sur 0 CDM' in text:
        await interaction.followup.send('Aucune CdM connue pour ' + monstre + '.', ephemeral=True)
        return
    await interaction.followup.send(embed=bestiaire_embed(text))

# Fiche trõll : lignes de la fiche texte SCIZ (gabarit TrollPrivate) rangées par rubrique,
# compétences et sortilèges lus directement dans les données (troll_lookup)
TROLL_HEAD = ('Points de vie', 'PA', 'DLA', 'Fatigue', 'Concentration', 'Position')
TROLL_CARACS = ('PdV', 'Attaque', 'Esquive', 'Réflexe/Stabilité', 'Dégâts', 'Régénération', 'Armure', 'Vue',
                'Maitrise Magique', 'Résistance Magique', 'Corpulence', 'Agilité', 'PI')
TROLL_TOUR = {'Durée normale du tour': 'Durée normale', 'Bonus/Malus sur la durée': 'Bonus/malus',
              'Augmentation due aux blessures': 'Blessures', 'Poids de l\'équipement': 'Équipement',
              'Durée du prochain tour': 'Prochain tour'}
TROLL_DATES = ('Vu le ', 'Mis à jour')  # dates de la fiche texte : remplacées par les sources

def _date(d):
    if d is None:
        return '?'
    return d.strftime('%d/%m à %Hh%M') if d.year == datetime.datetime.now().year else d.strftime('%d/%m/%Y')

def sources_footer(sources):
    lines = []
    if sources.get('seen'):
        lines.append('Position vue le ' + _date(sources['seen'][0]) + ' par ' + sources['seen'][1])
    if sources.get('sp4'):
        lines.append('Profil (script public) du ' + _date(sources['sp4']))
    if sources.get('aa'):
        lines.append('AA du ' + _date(sources['aa'][0]) + ' par ' + sources['aa'][1])
    return lines
SKILL_LINE_RE = re.compile(r'^.+? \d+% \(Niveau \d+\)')

# La fiche texte passe par les abréviations du format (« PV 210 », « ATT 3D6… », « Fat. : … ») : libellés complets ici
FICHE_LABELS = {'PV': 'Points de vie', 'Fat.': 'Fatigue', 'Conc.': 'Concentration', 'ATT': 'Attaque', 'ESQ': 'Esquive',
                'DEG': 'Dégâts', 'REG': 'Régénération', 'ARM': 'Armure', 'VUE': 'Vue', 'RM': 'Résistance Magique',
                'MM': 'Maitrise Magique'}

def _label(line):
    """« Libellé : valeur », ou « Libellé valeur » (« Niveau 52 », « DLA 18h35 ~04h59 », « PI 8/2220 »)."""
    if ' : ' in line:
        head, rest = line.split(' : ', 1)
    else:
        head, _, rest = line.partition(' ')
    return FICHE_LABELS.get(head, head), rest

def _chunks(lines, limit=1024):
    out, cur = [], ''
    for l in lines:
        l = l[:limit]
        if cur and len(cur) + len(l) + 1 > limit:
            out.append(cur)
            cur = ''
        cur += ('\n' if cur else '') + l
    if cur:
        out.append(cur)
    return out

def capa_lines(capas):
    """Une ligne par capacité, ses niveaux regroupés :
    « Pistage : 90 % (portée H 116, portée V 58) », « Insultes : niv. 1 90 %, niv. 2 82 % »."""
    grouped = []
    for c in capas:
        if grouped and grouped[-1]['nom'] == c['nom']:
            grouped[-1]['levels'].append(c)
        else:
            grouped.append({'nom': c['nom'], 'type': c['type'], 'levels': [c]})
    lines = {'Compétence': [], 'Sortilège': []}
    for g in grouped:
        pct = lambda c: (str(c['percent']) + ' %') if c['percent'] is not None else '?'
        if len(g['levels']) == 1:
            txt = g['nom'] + ' : ' + pct(g['levels'][0])
        else:
            txt = g['nom'] + ' : ' + ', '.join('niv. ' + str(c['niv']) + ' ' + pct(c) for c in g['levels'])
        values = next((c['values'] for c in reversed(g['levels']) if c['values']), None)
        if values:
            txt += ' (' + re.sub(r'\s*;\s*', ', ', values).strip() + ')'
        lines['Sortilège' if g['type'] == 'Sortilège' else 'Compétence'].append(txt)
    return lines

def troll_embed(text, blason, link, capas, sources):
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    title = lines.pop(0) if lines else 'Trõll'
    embed = discord.Embed(title=title[:256], url=link or None, colour=0x8c2f39)
    if blason and blason.startswith('http'):
        embed.set_thumbnail(url=blason)
    head, caracs, tour, desc = [], [], [], []
    for line in lines:
        if SKILL_LINE_RE.match(line):
            continue  # compétences et sortilèges : lus dans les données
        if line.startswith(TROLL_DATES):
            continue
        label, value = _label(line)
        value = value.strip()
        if not value:
            continue
        if label == 'Race':
            desc.insert(0, value)
        elif label == 'Niveau':
            desc.append('niveau ' + value)
        elif label in TROLL_HEAD:
            if label == 'Position':
                value = value.replace(' | ', ' / ')
            elif label == 'DLA':
                value = re.sub(r'\s*\|?\s*~', '\nsuivante ~', value, count=1)
            elif label == 'Concentration':
                value = value.split(' ')[0]
            head.append((label, value))
        elif label in TROLL_CARACS:
            if label in sources.get('from_aa', ()):
                value += ' (AA)'
            caracs.append((label, value))
        elif label in TROLL_TOUR:
            tour.append(TROLL_TOUR[label] + ' : ' + value)
        # le reste (bonus orphelins « +0/+0 »…) est ignoré
    if desc:
        embed.description = ' | '.join(desc)
    # Vie actuelle / totale : total = base + bonus phy + mag de la ligne « PdV : 150 +60/+0 »
    pdv = next((v for l, v in caracs if l == 'PdV'), '')
    m = re.match(r'^(\d+)\s*([-+]\d+)/([-+]\d+)', pdv)
    if m:
        head = [(l, v + ' / ' + str(sum(int(x) for x in m.groups())) if l == 'Points de vie' and v.isdigit() else v) for l, v in head]
    for label, value in head + caracs:
        embed.add_field(name=label, value=value[:1024], inline=True)
    if tour:
        embed.add_field(name='Durée du tour', value='\n'.join(tour)[:1024], inline=False)
    dates = sources_footer(sources)
    budget = 5800 - len(embed) - sum(len(d) + 1 for d in dates)
    for kind, title_ in (('Compétence', 'Compétences'), ('Sortilège', 'Sortilèges')):
        parts = _chunks(capa_lines(capas)[kind])
        for i, part in enumerate(parts):
            name = title_ if i == 0 else title_ + ' (suite)'
            if len(embed.fields) >= 25 or len(part) + len(name) > budget:
                break
            embed.add_field(name=name, value=part, inline=False)
            budget -= len(part) + len(name)
    if dates:
        embed.set_footer(text='\n'.join(dates)[:2048])
    return embed

async def autocomplete_troll(interaction: discord.Interaction, current: str):
    current = current.strip()
    if len(current) < 2:
        return []
    try:
        rows = await run_ac(db_search_trolls, current)
    except Exception:
        log('exception dans l\'auto-complétion des trõlls', err=True)
        traceback.print_exc()
        return []
    return [app_commands.Choice(name=(nom + ' (' + str(tid) + ') ' + (race or '?') + ' ' + str(niv or '?'))[:100], value=str(tid))
            for tid, nom, race, niv in rows]

@sciz_group.command(name='troll', description='Fiche d\'un trõll, d\'après ce que sait la coterie de ce salon')
@app_commands.describe(troll='Nom ou numéro : commencez à taper, puis choisissez dans la liste',
                       evenements='Nombre de derniers événements affichés (5 par défaut, 0 pour aucun, 25 au plus)')
@app_commands.autocomplete(troll=autocomplete_troll)
async def slash_troll(interaction: discord.Interaction, troll: str, evenements: app_commands.Range[int, 0, 25] = 5):
    await interaction.response.defer(thinking=True)
    troll = troll.strip()
    if not troll.isdigit():
        # Nom tapé sans choisir dans la liste : accepté s'il ne désigne qu'un trõll
        rows = await run_db(db_search_trolls, troll)
        exact = [r for r in rows if (r[1] or '').lower() == troll.lower()]
        rows = exact or rows
        if len(rows) != 1:
            await interaction.followup.send('Trõll introuvable : commencez à taper son nom et choisissez-le dans la liste.'
                                            if not rows else 'Plusieurs trõlls correspondent : choisissez-le dans la liste.', ephemeral=True)
            return
        troll = str(rows[0][0])
    try:
        res = await run_db(db_troll_fiche, interaction.channel_id, int(troll))
    except Exception:
        log('exception dans la fiche du trõll ' + troll, err=True)
        traceback.print_exc()
        await interaction.followup.send('Erreur à la lecture de la fiche.', ephemeral=True)
        return
    if res is False:
        await interaction.followup.send('Ce salon n\'est associé à aucune coterie : utilisez d\'abord /sciz register.', ephemeral=True)
        return
    if res is None:
        await interaction.followup.send('Aucune donnée de coterie pour ce trõll (' + troll + ').', ephemeral=True)
        return
    log('command PROCESSED from discord /sciz troll ' + troll)
    await send_fiche(interaction, troll_embed(*res), int(troll), evenements)

def _range(r, unit=''):
    lo, hi = r
    if lo is None and hi is None:
        return None
    if lo == hi:
        return str(lo) + unit
    return (str(lo) if lo is not None else '?') + '-' + (str(hi) if hi is not None else '?') + unit

MOB_FIELDS = (('Niveau', 'niv', ''), ('PV', 'pdv', ''), ('ATT', 'att', 'D6'), ('ESQ', 'esq', 'D6'), ('DEG', 'deg', 'D3'),
              ('REG', 'reg', 'D3'), ('ARM', 'arm', 'D3'), ('ARMP', 'arm_phy', ''), ('ARMM', 'arm_mag', ''), ('VUE', 'vue', ''),
              ('MM', 'mm', ''), ('RM', 'rm', ''))

def mob_embed(f):
    m = f['mob']
    embed = discord.Embed(title=f['titre'][:256], url=f['lien'] or None, colour=0x8c2f39)
    if f.get('blason') and f['blason'].startswith('http'):
        embed.set_thumbnail(url=f['blason'])
    if m.race:
        embed.description = m.race
    if f['blessure'] is not None:
        vie = _range(f['vie']) if f['vie'] else None
        embed.add_field(name='Blessure', value=str(f['blessure']) + '%' + (', vie ' + vie if vie else ''), inline=True)
    if f['pos']:
        x, y, n, at, by, with_ = f['pos']
        embed.add_field(name='Position', value='%s / %s / %s\nvu le %s%s' % (x, y, n, at.strftime('%d/%m %Hh%M'),
                        (' par ' + f['vu_par']) if f.get('vu_par') else ''), inline=True)
    if f['aggro']:
        at, troll_id, nom, source, _ = f['aggro']
        embed.add_field(name='Aggro', value='%s\n%s le %s' % (nom if troll_id is None else '%s (%s)' % (nom, troll_id), source, at.strftime('%d/%m %Hh%M')), inline=True)
    for label, attr, unit in MOB_FIELDS:
        v = _range(f[attr], unit)
        if v:
            embed.add_field(name=label, value=v, inline=True)
    if f['capa_desc']:
        capa = f['capa_desc'] + (' : ' + f['capa_effet'].strip() if f['capa_effet'] else '') + (' | %s tours' % f['capa_tour'] if f['capa_tour'] else '')
        embed.add_field(name='Capacité spéciale', value=format_capacite(capa)[:1024] or capa[:1024], inline=False)
    autres = [(k, f[a]) for k, a in (('Attaques/tour', 'nb_att_tour'), ('Vitesse', 'vit_dep'), ('Voit le caché', 'vlc'),
                                     ('Attaque à distance', 'att_dist'), ('Attaque magique', 'att_mag'), ('Vole', 'vole'))] 
    autres = [k + ' : ' + ('oui' if v is True else 'non' if v is False else str(v)) for k, v in autres if v not in (None, '')]
    if autres:
        embed.add_field(name='Divers', value='\n'.join(autres)[:1024], inline=False)
    if f['maj']:
        embed.set_footer(text='CdM et événements de la coterie, dernière mise à jour le ' + f['maj'].strftime('%d/%m/%Y %Hh%M'))
    return embed

async def autocomplete_mob(interaction: discord.Interaction, current: str):
    try:
        rows = await run_ac(db_mob_choices, interaction.channel_id, current.strip())
    except Exception:
        log('exception dans l\'auto-complétion des monstres', err=True)
        traceback.print_exc()
        return []
    return [app_commands.Choice(name=('%s [%s] (%s)' % (nom, age, mid) if age else '%s (%s)' % (nom, mid))[:100], value=str(mid))
            for mid, nom, age in rows]

@sciz_group.command(name='mob', description='Fiche d\'un monstre, d\'après ce que sait la coterie de ce salon')
@app_commands.describe(monstre='Derniers monstres de la coterie, ou tapez un nom ou un numéro',
                       evenements='Nombre de derniers événements affichés (5 par défaut, 0 pour aucun, 25 au plus)')
@app_commands.autocomplete(monstre=autocomplete_mob)
async def slash_monstre(interaction: discord.Interaction, monstre: str, evenements: app_commands.Range[int, 0, 25] = 5):
    await interaction.response.defer(thinking=True)
    monstre = monstre.strip()
    if not monstre.isdigit():
        rows = await run_db(db_mob_choices, interaction.channel_id, monstre)
        if len(rows) != 1:
            await interaction.followup.send('Monstre introuvable : commencez à taper son nom ou son numéro et choisissez-le dans la liste.'
                                            if not rows else 'Plusieurs monstres correspondent : choisissez-le dans la liste.', ephemeral=True)
            return
        monstre = str(rows[0][0])
    try:
        f = await run_db(db_mob_fiche, interaction.channel_id, int(monstre))
    except Exception:
        log('exception dans la fiche du monstre ' + monstre, err=True)
        traceback.print_exc()
        await interaction.followup.send('Erreur à la lecture de la fiche.', ephemeral=True)
        return
    if f is False:
        await interaction.followup.send('Ce salon n\'est associé à aucune coterie : utilisez d\'abord /sciz register.', ephemeral=True)
        return
    if f is None:
        await interaction.followup.send('Aucune donnée de coterie pour ce monstre (' + monstre + ').', ephemeral=True)
        return
    log('command PROCESSED from discord /sciz mob ' + monstre)
    await send_fiche(interaction, mob_embed(f), int(monstre), evenements)

def _pv_mark(pdv, pdv_max):
    if pdv is None or not pdv_max:
        return '⚪'
    ratio = pdv / pdv_max
    if ratio >= 0.75:
        return '🟢'
    if ratio >= 0.5:
        return '🟡'
    if ratio >= 0.25:
        return '🟠'
    return '🔴'

def _hm(d, now):
    """« 14h12 », ou « 20/12 01h06 » si ce n'est pas aujourd'hui"""
    return d.strftime('%Hh%M') if d.date() == now.date() else d.strftime('%d/%m %Hh%M')

REPORT_MAX = datetime.timedelta(days=2)   # au-delà, profil trop ancien : membre seulement nommé en bas

def _recents(rows, now):
    """(membres à afficher, profils trop anciens : DLA inconnue, ou reportée depuis plus de REPORT_MAX)"""
    recent = lambda r: r['dla'] is not None and (not r['stale'] or now - r['dla'] <= REPORT_MAX)
    return [r for r in rows if recent(r)], [r for r in rows if not recent(r)]

def dla_lines(rows, now):
    """/sciz dla : du plus grand nombre de PA jouables au plus petit (DLA passée : PA restants + 6 à l'activation),
    puis par DLA. Renvoie (lignes, notes de bas d'encart)."""
    shown, old = _recents(rows, now)
    live = [r for r in shown if not r['stale']]
    jouables = lambda r: (r['pa'] or 0) + (6 if r['dla_passed'] else 0)
    lines = []
    for r in sorted(live, key=lambda r: (-jouables(r), r['dla'])):
        pa = '**PA** ' + ('%d+6' % (r['pa'] or 0) if r['dla_passed'] else str(r['pa'] if r['pa'] is not None else '?'))
        lines.append(pa + ' | ' + r['nom'] + ' (' + str(r['id']) + ') | **DLA** ' + r['dla'].strftime('%Hh%M')
                     + (' → ~' + r['dla_next'].strftime('%Hh%M') if r['dla_next'] else ''))   # heure seule : le jour se devine
    return lines, [("DLA dépassée depuis plus d'un tour", [r for r in shown if r['stale']]), ('Sans DLA récente', old)]

PV_TOURS = 5   # /sciz pv : activations à venir regardées

def pv_lines(rows, now):
    """/sciz pv : PV, régénération et PV à la réactivation. Pastille et ordre : le plus bas des PV actuels et du pire cas à
    la réactivation, du plus menacé au moins blessé ; pastille noire si le pire cas tue. Puis REG et PV des PV_TOURS
    activations suivantes, à chaque changement (« T+2 PV -58 »), s'il y a une perte de PV ou un malus de REG. « Full » : au maximum, encore au maximum après la
    réactivation dans le pire cas, et sans perte de PV aux suivantes. Renvoie (lignes, notes)."""
    shown, old = _recents(rows, now)
    out, full = [], []
    for r in shown:
        tours = troll_lookup.reg_pv_tours(r, PV_TOURS)
        reg, pv = tours[0][:2]
        # Tours suivants (décumul recalculé à chacun), écrits seulement s'ils font perdre des PV ou si la régénération
        # estimée (2 PV par D3 en moyenne, plus les bonus) y serait négative ; seul ce qui est en cause est écrit
        de = r['reg_de'] if r['reg_de'] is not None else 0
        suite = []
        for i, (g, x, _, _) in enumerate(tours[1:], 2):
            t = (' **REG** %sD3 %+d' % (r['reg_de'] if r['reg_de'] is not None else '?', g) if 2 * de + g < 0 else '') + (' **PV** %+d' % x if x < 0 else '')
            if t:
                suite.append('T+%d' % i + t)
        p, m = r['pdv'], r['pdv_max']
        lo, hi = troll_lookup.pv_reactivation(p, m, r['reg_de'], reg, pv)
        if p is not None and m and p >= m and (lo >= m if lo is not None else pv >= 0 and reg >= 0) and all(x[1] >= 0 for x in tours[1:]):
            full.append(r)
            continue
        mort = lo is not None and lo <= 0
        bas = min(p, lo) if p is not None and lo is not None else p
        quand = 'Activable' if r['dla_passed'] else '**DLA** ' + _hm(r['dla'], now)
        est = '?' if lo is None else str(max(lo, 0)) if lo == hi else '%d à %d' % (max(lo, 0), max(hi, 0))
        line = (('⚫' if mort else _pv_mark(bas, m)) + ' ' + r['nom'] + ' (' + str(r['id']) + ') | **PV** '
                + (str(p) if p is not None else '?') + '/' + (str(m) if m else '?') + ' | **REG** '
                + (str(r['reg_de']) if r['reg_de'] is not None else '?') + 'D3' + (' %+d' % reg if reg else '')
                + (' **PV** %+d' % pv if pv else '') + ' | ' + quand + ' => ' + est + ' PV' + ''.join(' | ' + x for x in suite))
        out.append(((not mort, bas / m if bas is not None and m else 0), line))
    lines = [l for _, l in sorted(out, key=lambda x: x[0])]
    return lines, [('Full', full), ('Sans DLA récente', old)]

def status_lines(rows, now):
    """/sciz status : état, concentration, fatigue, puis malus nets (BM et équipement compensés), et ceux du
    prochain tour s'il en reste et qu'ils changent. Ordre alphabétique. Renvoie (lignes, notes)."""
    shown, old = _recents(rows, now)
    lines, rien = [], []
    for r in sorted(shown, key=lambda r: r['nom'].lower()):
        parts = list(r['states'])
        if r['concentration']:
            parts.append('**CONC** %+d%%' % r['concentration'])
        if r['fatigue']:
            parts.append('**FAT** %s' % r['fatigue'])
        cur, nxt = (re.sub(r'\b(ATT|ESQ|DEG|ARM|VUE|RM|MM|TOUR)\b', r'**\1**', t) for t in troll_lookup.malus_status(r))
        malus = ' → '.join(x for x in (cur, nxt if nxt != cur else '') if x)
        parts += ['→ ' + malus if not cur and malus else malus] if malus else []
        if parts:
            lines.append(r['nom'] + ' (' + str(r['id']) + ') : ' + ' | '.join(parts))
        else:
            rien.append(r)
    return lines, [('Rien à signaler', rien), ('Sans DLA récente', old)]

def etat_embeds(nom, rows, hidden, build):
    """Encarts de /sciz dla, pv ou status (découpés pour rester dans les limites de Discord)."""
    now = datetime.datetime.now()
    lines, notes = build(rows, now)
    if not lines:
        lines.append('Rien à signaler.' if rows else 'Aucun membre ne partage son profil dans cette coterie.')
    chunks, cur = [], ''
    for l in lines:
        if cur and len(cur) + len(l) + 1 > 3900:
            chunks.append(cur)
            cur = ''
        cur += l[:3900] + '\n'
    chunks.append(cur)
    embeds = [discord.Embed(title=nom + (' (suite)' if i else ''), description=c.strip(), color=0x8b5a2b) for i, c in enumerate(chunks)]
    notes = [label + ' : ' + ', '.join(m['nom'] for m in sorted(l, key=lambda m: m['nom'].lower()))
             for label, l in notes + [('Profil non partagé ou vide', hidden)] if l]
    if notes:
        embeds[-1].set_footer(text='\n'.join(notes)[:2048])
    return embeds

def group_embeds(embeds, limit=5800):
    """Regroupe les encarts en messages de 10 encarts et 6 000 caractères au plus."""
    msgs, cur, size = [], [], 0
    for e in embeds:
        n = len(e)
        if cur and (size + n > limit or len(cur) == 10):
            msgs.append(cur)
            cur, size = [], 0
        cur.append(e)
        size += n
    if cur:
        msgs.append(cur)
    return msgs

async def send_etat(interaction, commande, build):
    await interaction.response.defer(thinking=True)
    try:
        res = await run_db(db_coterie_status, interaction.channel_id)
    except Exception:
        log('exception dans /sciz ' + commande, err=True)
        traceback.print_exc()
        await interaction.followup.send('Erreur à la lecture de la coterie.', ephemeral=True)
        return
    if res is False:
        await interaction.followup.send('Ce salon n\'est associé à aucune coterie : utilisez d\'abord /sciz register.', ephemeral=True)
        return
    embeds = [e for nom, rows, hidden in res for e in etat_embeds(nom, rows, hidden, build)]
    log('command PROCESSED from discord /sciz ' + commande)
    for group in group_embeds(embeds):
        await interaction.followup.send(embeds=group)

@sciz_group.command(name='dla', description='Qui peut jouer : PA jouables et DLA des membres de la coterie')
async def slash_dla(interaction: discord.Interaction):
    await send_etat(interaction, 'dla', dla_lines)

@sciz_group.command(name='pv', description='PV des membres de la coterie et estimation à la réactivation')
async def slash_pv(interaction: discord.Interaction):
    await send_etat(interaction, 'pv', pv_lines)

@sciz_group.command(name='status', description='État, concentration, fatigue et malus des membres de la coterie')
async def slash_status(interaction: discord.Interaction):
    await send_etat(interaction, 'status', status_lines)

async def autocomplete_event(interaction: discord.Interaction, current: str):
    try:
        rows = await run_ac(db_event_choices, interaction.channel_id, current.strip())
    except Exception:
        log('exception dans l\'auto-complétion de /sciz event', err=True)
        traceback.print_exc()
        return []
    return [app_commands.Choice(name=('%s [%s] (%s)' % (nom, age, i) if age else '%s (%s)' % (nom, i))[:100], value=str(i)) for i, nom, age in rows]

@sciz_group.command(name='event', description='Derniers événements d\'un trõll ou d\'un monstre, vus par la coterie de ce salon')
@app_commands.describe(qui='Trõlls et monstres des derniers événements de la coterie, ou tapez un nom ou un numéro',
                       filtre='Seulement les événements qui contiennent ce texte (chaque mot), par exemple : CdM, Insulte, Baroufle',
                       nombre='Nombre d\'événements (5 par défaut, 15 au plus)')
@app_commands.autocomplete(qui=autocomplete_event)
async def slash_event(interaction: discord.Interaction, qui: str, filtre: str = None, nombre: app_commands.Range[int, 1, 15] = 5):
    await interaction.response.defer(thinking=True)
    qui = qui.strip()
    if not qui.isdigit():
        rows = await run_db(db_event_choices, interaction.channel_id, qui)
        if len(rows) != 1:
            await interaction.followup.send('Introuvable : commencez à taper un nom ou un numéro et choisissez dans la liste.'
                                            if not rows else 'Plusieurs correspondent : choisissez dans la liste.', ephemeral=True)
            return
        qui = str(rows[0][0])
    try:
        res = await run_db(db_events, interaction.channel_id, int(qui), nombre, filtre)
    except Exception:
        log('exception dans /sciz event ' + qui, err=True)
        traceback.print_exc()
        await interaction.followup.send('Erreur à la lecture des événements.', ephemeral=True)
        return
    if res is False:
        await interaction.followup.send('Ce salon n\'est associé à aucune coterie : utilisez d\'abord /sciz register.', ephemeral=True)
        return
    nom, lines = res
    titre = 'Derniers événements de %s (%s)' % (nom, qui) + (' : « %s »' % filtre.strip() if filtre and filtre.strip() else '')
    log('command PROCESSED from discord /sciz event ' + qui)
    vide = 'Aucun événement contenant « %s » parmi les derniers de la coterie.' % filtre.strip() if filtre and filtre.strip() else None
    await interaction.followup.send(embed=last_events_embed(lines, titre[:256], vide))

def _h(t, now=None):
    now = now or datetime.datetime.now()
    return t.strftime('%Hh%M' if t.date() == now.date() else '%d/%m %Hh%M')

def recap_embed(r):
    """Carte de /sciz recap : PV restants d'abord, prochaine réactivation, puis les faits depuis la première blessure."""
    e, out, now = r['etat'], [], datetime.datetime.now()
    abr = (sg.format or {}).get(sg.CONF_FORMAT_ABREVIATIONS) or {}
    m = r['pv_max'] if r['pv_max'] and None not in r['pv_max'] else None
    if e['mort'] or r['mort']:
        out.append('💀 **Mort**' + (' le %s (%s)' % (_h(e['mort']['t'], now), sg.no.abbreviate(e['mort']['texte'].split(' : ')[0], abr)) if e['mort'] else ''))
    elif r['membre']:
        out.append(r['membre'])
    elif e['lo'] is not None:
        rng = lambda a, b: str(a) if a == b else '%d-%d' % (a, b)
        out.append('**%s**%s PV' % (rng(e['lo'], e['hi']), '/' + rng(*m) if m else '') + (' (%s%%)' % rng(100 * e['lo'] // m[1], min(100, -(-100 * e['hi'] // m[0])) if m[0] else 100) if m else ''))
        if e.get('prochaine'):
            p0, p1 = e['prochaine']
            out.append('DLA %s | Prochaine %s-%s (%s)' % (_h(e['derniere'], now), _h(p0, now), _h(p1, now), rng(*r['tour']) + 'h'))
            if e.get('gain') and r['reg']:
                a, b = e['gain']
                apres = (e['lo'] + a, min(e['hi'] + b, m[1]) if m else e['hi'] + b)
                out.append('Réactivation : %s PV (+%s PV%s)' % (rng(*apres), rng(a, b), ', REG -%d' % e['malus'] if e['malus'] else ''))
    else:
        out.append('PV restants inconnus : ni PV max, ni CdM ou AA.')
    lignes = ['`%s` %s' % (_h(t, now), sg.no.abbreviate(texte, abr)) for t, texte in reversed(r['lignes'])]   # les plus récents en haut
    corps = []
    for l in lignes:
        if sum(len(x) + 1 for x in corps) + len(l) > 3300:
            break
        corps.append(l)
    if len(corps) < len(lignes):
        corps.append('… %d plus ancien(s)' % (len(lignes) - len(corps)))
    return discord.Embed(title=('Recap : ' + r['nom'])[:256], url=r['lien'] or None,
                         description='\n'.join(out + ([''] + corps if corps else [])), colour=COLOR_FICHE)

@sciz_group.command(name='recap', description='Bilan des PV d\'un trõll ou d\'un monstre, d\'après les événements de la coterie de ce salon')
@app_commands.describe(qui='Trõlls et monstres des derniers événements de la coterie, ou tapez un nom ou un numéro')
@app_commands.autocomplete(qui=autocomplete_event)
async def slash_recap(interaction: discord.Interaction, qui: str):
    await interaction.response.defer(thinking=True)
    qui = qui.strip()
    if not qui.isdigit():
        rows = await run_db(db_event_choices, interaction.channel_id, qui)
        if len(rows) != 1:
            await interaction.followup.send('Introuvable : commencez à taper un nom ou un numéro et choisissez dans la liste.'
                                            if not rows else 'Plusieurs correspondent : choisissez dans la liste.', ephemeral=True)
            return
        qui = str(rows[0][0])
    try:
        r = await run_db(db_recap, interaction.channel_id, int(qui))
    except Exception:
        log('exception dans /sciz recap ' + qui, err=True)
        traceback.print_exc()
        await interaction.followup.send('Erreur à la lecture des événements.', ephemeral=True)
        return
    if r is False:
        await interaction.followup.send('Ce salon n\'est associé à aucune coterie : utilisez d\'abord /sciz register.', ephemeral=True)
        return
    if r is None:
        await interaction.followup.send('Rien de connu par la coterie sur %s ces %d derniers jours.' % (qui, recap.JOURS), ephemeral=True)
        return
    log('command PROCESSED from discord /sciz recap ' + qui)
    await interaction.followup.send(embed=recap_embed(r))

# Réponse de /sciz ping : en image, car un dessin en texte se replie sur téléphone
PING_IMAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ping.png')

@sciz_group.command(name='ping', description='Vérifier que SCIZ répond')
async def slash_ping(interaction: discord.Interaction):
    log('command PROCESSED from discord /sciz ping')
    await interaction.response.send_message(file=discord.File(PING_IMAGE, description='La chauve-souris SCIZ dit pong'), ephemeral=True)

@sciz_group.error
async def sciz_group_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        text = 'Réservé aux membres qui peuvent gérer les salons.'
    else:
        log('erreur de commande / : ' + repr(error), err=True)
        text = 'Erreur au traitement de la commande.'
    try:
        if interaction.response.is_done():
            await interaction.followup.send(text, ephemeral=True)
        else:
            await interaction.response.send_message(text, ephemeral=True)
    except discord.HTTPException:
        pass


class ScizBot(discord.Client):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        self.tree.add_command(sciz_group)
        try:
            synced = await self.tree.sync()
            log('commandes / synchronisées : ' + ', '.join(c.name for c in synced))
        except Exception:
            log('échec de synchronisation des commandes /', err=True)
            traceback.print_exc()
        self.sciz_task = asyncio.create_task(sciz_fetch_events(SCIZ_INTERVAL))
        self.sciz_task.add_done_callback(_on_fetch_task_done)
        self.calendrier_task = asyncio.create_task(sciz_calendrier())


# MAIN
if __name__ == '__main__':
    # Config
    with codecs.open(CONF_FILE, 'r', DEFAULT_CHARSET) as fp:
        conf = yaml.safe_load(fp)
    conf_discord = conf[CONF_DISCORD_SECTION]
    with codecs.open(CONF_SCIZ, 'r', DEFAULT_CHARSET) as fp:
        sg.conf = yaml.safe_load(fp)
    # Fichiers de regex, format et formules, comme sciz.py : sans eux, les fiches
    # (bestiaire, requêtes) sortent vides
    instance = sg.conf[sg.CONF_INSTANCE_SECTION]
    for attr, key in (('regex', sg.CONF_INSTANCE_REGEX_FILE), ('format', sg.CONF_INSTANCE_FORMAT_FILE), ('formulas', sg.CONF_INSTANCE_FORMULA_FILE)):
        with codecs.open(os.path.join(os.path.dirname(CONF_SCIZ), instance[key]), 'r', DEFAULT_CHARSET) as fp:
            setattr(sg, attr, yaml.safe_load(fp))

    # Composants SCIZ
    sg.req = Requester()
    sg.no = Notifier()
    sg.db = SqlHelper('botDiscord')

    # Bot : uniquement des commandes /, pas besoin de lire le contenu des messages
    bot = ScizBot(intents=Intents.default())

    @bot.event
    async def on_ready():
        await bot.change_presence(activity=Game(name='Mountyhall'))
        log('Logged in as ' + bot.user.name + ' (' + str(len(bot.guilds)) + ' serveurs)')

    # Lancement
    try:
        bot.run(conf_discord[CONF_DISCORD_TOKEN])
    except Exception as e:
        log('crash : ' + repr(e), err=True)
        traceback.print_exc()
        sys.exit(1)
