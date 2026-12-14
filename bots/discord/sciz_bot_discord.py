#!/usr/bin/env python3
#coding: utf-8

# Bot Discord SCIZ
# Lancement : depuis ce dossier, avec PYTHONPATH=/sciz (voir README.md)

# IMPORTS
from modules.sql_helper import SqlHelper, unaccent
import modules.globals as sg
from modules.requester import Requester
from modules.notifier import Notifier
import modules.troll_lookup as troll_lookup
from classes.coterie import Coterie
from classes.coterie_hook import Hook
from classes.event import Event
from classes.event_cdm import cdmEvent
from classes.being_mob import Mob
from classes.being_mob_meta import MetaMob
from sqlalchemy import sql, asc, func, or_
import jwt

import unicodedata
import sys, os, re, asyncio, codecs, datetime, traceback, concurrent.futures
import yaml
import discord
from discord import Game, Intents, app_commands

# CONSTS
DEFAULT_CHARSET = 'utf-8'
SCIZ_INTERVAL = 5                   # secondes entre deux tournées de notifications
EVENTS_MAX_AGE = datetime.timedelta(hours=24)
DISCORD_MAX_LEN = 2000              # limite Discord par message
CONF_FILE = 'sciz_discord.yaml'
CONF_SCIZ = '../../confs/sciz_main.yaml'
AUTOCOMPLETE_MAX = 25               # limite Discord des propositions d'auto-complétion
CONF_DISCORD_SECTION = 'discord'
CONF_DISCORD_TOKEN = 'token'
HOOK_TYPE = 'Discord'


# LOG
def log(*parts, err=False):
    prefix = '*** ' if err else ''
    print(prefix + datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), *parts,
          file=sys.stderr if err else sys.stdout, flush=True)


# MESSAGES
def split_message(text, limit=DISCORD_MAX_LEN):
    """Découpe un texte en morceaux <= limit, de préférence sur les retours à la ligne."""
    chunks = []
    text = text.strip('\n')
    while len(text) > limit:
        cut = text.rfind('\n', 0, limit + 1)
        if cut <= 0:
            cut = limit
        chunks.append(text[:cut])
        text = text[cut:].lstrip('\n')
    if text:
        chunks.append(text)
    return chunks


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

def db_list_hook_ids():
    rows = sg.db.session.query(Hook.id).filter(Hook.channel_id != None, Hook.type == HOOK_TYPE).order_by(Hook.id).all()
    return [r[0] for r in rows]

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
    for event in events:
        if event.owner_id in users_id_propagation:
            info['events'].append({'id': event.id, 'message': sg.no.stringify(event, hook.format), 'skip': False})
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
    res = sg.db.session.execute(
        sql.text("update hook set channel_id=:c where id=:h and type=:t and jwt=:j"),
        {'c': str(channel_id), 'h': hook_id, 't': HOOK_TYPE, 'j': token})
    sg.db.session.commit()
    if res.rowcount == 0:
        return 0, None
    hook = sg.db.session.get(Hook, hook_id)
    return res.rowcount, (hook.coterie.nom if hook is not None and hook.coterie is not None else None)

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

def db_search_trolls(channel_id, text):
    seen, res = set(), []
    for coterie in db_channel_coteries(channel_id):
        for tid, nom, race, niv in troll_lookup.search_trolls(coterie, text):
            if tid not in seen:
                seen.add(tid)
                res.append((tid, nom, race, niv))
    return res[:AUTOCOMPLETE_MAX]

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

    n_sent = n_empty = n_none = 0
    for event in to_send:
        message = event['message']
        try:
            if message is None:
                n_none += 1
            elif message.strip() == '':
                n_empty += 1
            else:
                for chunk in split_message(message):
                    await channel.send(chunk)
                n_sent += 1
            processed.add(event['id'])
        except (discord.NotFound, discord.Forbidden) as e:
            log('envoi refusé par Discord (' + str(e) + '), messages restants abandonnés : ' + tag)
            processed.update(e2['id'] for e2 in to_send)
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

async def sciz_fetch_events(interval):
    log('waiting for bot ready...')
    await bot.wait_until_ready()
    log('got bot ready...')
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

async def do_register(channel_id, token):
    """Renvoie (succès, message, nom de la coterie)."""
    token = (token or '').strip()
    try:
        payload = jwt.decode(token, sg.conf[sg.CONF_WEB_SECTION][sg.CONF_WEB_SECRET],
                             algorithms=['HS256'], options={'verify_sub': False})
        hook_id = int(payload['identity'])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        log('register : code invalide, canal ' + str(channel_id))
        return False, MSG_REGISTER_BAD, None
    try:
        n, coterie_nom = await run_db(db_register, hook_id, token, channel_id)
    except Exception:
        log('exception sur register, canal ' + str(channel_id), err=True)
        traceback.print_exc()
        return False, MSG_REGISTER_ERR, None
    if n == 0:
        log("échec à l'enregistrement du hook (jeton non reconnu), canal " + str(channel_id))
        return False, MSG_REGISTER_BAD, None
    log('Hook enregistré pour le canal ' + str(channel_id) + ', hook.id=' + str(hook_id))
    return True, 'Hook enregistré pour le canal', coterie_nom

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
    ok, message, coterie_nom = await do_register(interaction.channel_id, jeton)
    if not ok:
        await interaction.followup.send(message, ephemeral=True)
        return
    nom = coterie_nom or 'la coterie'
    # Message public : annonce au salon, et vérifie que le bot peut y écrire
    try:
        await interaction.channel.send('Ce salon reçoit maintenant les notifications de **' + nom + '**.')
    except discord.HTTPException:
        await interaction.followup.send('Hook enregistré pour **' + nom + "**, mais SCIZ n'a pas le droit d'écrire dans ce salon : "
                                        "donnez-lui les permissions « Voir le salon » et « Envoyer des messages ».", ephemeral=True)
        return
    await interaction.followup.send('Hook enregistré pour **' + nom + '**.', ephemeral=True)

@sciz_group.command(name='unregister', description='Ne plus recevoir les notifications SCIZ dans ce salon')
@app_commands.checks.has_permissions(manage_channels=True)
async def slash_unregister(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)
    await interaction.followup.send(await do_unregister(interaction.channel_id))


# BLOCS ALIGNÉS (chasse fixe) ---------------------------------------------------------------------------
def _w(text):
    """Largeur affichée : caractères combinants nuls, caractères larges doubles."""
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in text)

def _pad(text, width, right=False):
    fill = ' ' * max(0, width - _w(text))
    return fill + text if right else text + fill

def _cut(text, width):
    """Tronque à la largeur donnée, avec « … »."""
    if _w(text) <= width:
        return text
    while text and _w(text) > width - 1:
        text = text[:-1]
    return text.rstrip() + '…'

def kv_lines(rows, maxw=44):
    """Libellés alignés à gauche, valeurs alignées à droite ; si c'est trop large pour un
    téléphone, valeurs alignées à gauche juste après la colonne des libellés.
    rows : (libellé, valeur) ou (libellé, valeur, [lignes de détail indentées])."""
    if not rows:
        return []
    lw = max(_w(r[0]) for r in rows)
    vw = max(_w(r[1]) for r in rows)
    right = lw + 2 + vw <= maxw
    out = []
    for r in rows:
        out.append((_pad(r[0], lw) + '  ' + (_pad(r[1], vw, True) if right else r[1])).rstrip())
        out += ['  ' + d for d in (r[2] if len(r) > 2 else [])]
    return out

FENCE = '`' * 3

def code_blocks(lines, limit=1024):
    """Lignes -> blocs de code de limit caractères au plus (une ligne n'est jamais coupée en deux blocs)."""
    out, cur = [], []
    size = 8
    for l in lines:
        l = l.replace(FENCE, "'" * 3)[:limit - 8]
        if cur and size + len(l) + 1 > limit:
            out.append(FENCE + '\n' + '\n'.join(cur) + '\n' + FENCE)
            cur, size = [], 8
        cur.append(l)
        size += len(l) + 1
    if cur:
        out.append(FENCE + '\n' + '\n'.join(cur) + '\n' + FENCE)
    return out

def parse_mob(value):
    """« Nom [Âge] » -> (nom, âge), sinon None."""
    m = re.match(r'^\s*(.+?)\s*\[([^\]]+)\]\s*$', value or '')
    return (m.group(1), m.group(2)) if m else None

def format_capacite(text):
    """Capacité spéciale -> texte lisible sur plusieurs lignes. Deux formats :
    « Spores ; Esquive | Vue ; 2T ; De zone » (ancien) et
    « Spores — Esquive, Vue · 2 tours · de zone » (actuel). Durée et portée facultatives."""
    text = text.strip()
    if ';' in text:
        parts = [p.strip() for p in text.split(';')]
        nom = parts[0]
        effets = [e.strip() for e in parts[1].split('|') if e.strip()] if len(parts) > 1 else []
        rest, tour_re = parts[2:], r'^(\d+)\s*T$'
    else:
        head, *rest = [p.strip() for p in text.split(' · ')]
        nom, _, eff = head.partition(' — ')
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
        lines.append(' · '.join(meta))
    return '\n'.join(lines)

def bestiaire_embed(text):
    """Met en forme la fiche texte du bestiaire : caractéristiques alignées, capacité spéciale à part."""
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    title = lines.pop(0) if lines else 'Bestiaire'
    embed = discord.Embed(title=title[:256], colour=0x8c2f39)
    rows, capa = [], None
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
                capa = format_capacite(value)
            elif value.strip():
                rows.append((label.strip(), value.strip()))
        else:
            label, _, value = line.partition(' ')   # « Niveau 21-23 »
            rows.append((label, value.strip() or '-'))
    for i, block in enumerate(code_blocks(kv_lines(rows))):
        embed.add_field(name='Caractéristiques' if i == 0 else 'Caractéristiques (suite)', value=block, inline=False)
    if capa:
        embed.add_field(name='Capacité spéciale', value=capa[:1024], inline=False)
    return embed

async def autocomplete_monstre(interaction: discord.Interaction, current: str):
    if len(current.strip()) < 2:
        return []
    try:
        names = await run_db(db_search_mobs, current)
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

def _label(line):
    """« Libellé : valeur », ou « Libellé valeur » (« Niveau 52 », « DLA 18h35 | ~04h59 », « PI 8/2220 »)."""
    if ' : ' in line:
        return line.split(' : ', 1)
    head, _, rest = line.partition(' ')
    return head, rest

def capa_rows(capas):
    """Compétences et sortilèges -> {type: [(nom, maîtrise, [détail])]} ; niveaux regroupés :
    « 90 % », « niv. 1-5 90 % » (tous égaux), « niv. 1-2 89/52 % »."""
    grouped = []
    for c in capas:
        if grouped and grouped[-1]['nom'] == c['nom']:
            grouped[-1]['levels'].append(c)
        else:
            grouped.append({'nom': c['nom'], 'type': c['type'], 'levels': [c]})
    rows = {'Compétence': [], 'Sortilège': []}
    for g in grouped:
        pcts = [str(c['percent']) if c['percent'] is not None else '?' for c in g['levels']]
        if len(pcts) == 1:
            pct = pcts[0] + ' %'
        else:
            nivs = 'niv. ' + str(g['levels'][0]['niv']) + '-' + str(g['levels'][-1]['niv'])
            pct = nivs + ' ' + (pcts[0] if len(set(pcts)) == 1 else '/'.join(pcts)) + ' %'
        values = next((c['values'] for c in reversed(g['levels']) if c['values']), None)
        detail = [re.sub(r'\s*;\s*', ' · ', values).strip()] if values else []
        rows['Sortilège' if g['type'] == 'Sortilège' else 'Compétence'].append((g['nom'], pct, detail))
    return rows

HEAD_LABELS = {'Points de vie': 'PV', 'PA': 'PA', 'DLA': 'DLA', 'Fatigue': 'Fatigue',
               'Concentration': 'Concentration', 'Position': 'Position'}
TOUR_ORDER = ('Durée normale', 'Bonus/malus', 'Blessures', 'Équipement', 'Prochain tour')

def troll_embed(text, blason, link, capas, sources):
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    title = lines.pop(0) if lines else 'Trõll'
    embed = discord.Embed(title=title[:256], url=link or None, colour=0x8c2f39)
    if blason and blason.startswith('http'):
        embed.set_thumbnail(url=blason)
    head, caracs, tour, desc = [], [], [], []
    for line in lines:
        if SKILL_LINE_RE.match(line) or line.startswith(TROLL_DATES):
            continue  # compétences : lues dans les données ; dates : remplacées par les sources
        label, value = _label(line)
        value = value.strip()
        if not value:
            continue
        if label == 'Race':
            desc.insert(0, value)
        elif label == 'Niveau':
            desc.append('niveau ' + value)
        elif label in TROLL_HEAD:
            if label == 'DLA':
                dla, _, nxt = value.partition(' | ~')
                head.append(('DLA', dla.strip()))
                if nxt:
                    head.append(('DLA suivante', '~' + nxt.strip()))
                continue
            if label == 'Position':
                value = value.replace(' | ', ' · ').replace(' = ', ' ')
            elif label == 'Concentration':
                value = value.split(' ')[0].replace('%', ' %')
            head.append((HEAD_LABELS[label], value))
        elif label in TROLL_CARACS:
            caracs.append((label, value + (' (AA)' if label in sources.get('from_aa', ()) else '')))
        elif label in TROLL_TOUR:
            tour.append((TROLL_TOUR[label], value[:-1] if re.match(r'^-?\d+h\d+m$', value) else value))
    if desc:
        embed.description = ' · '.join(desc)
    tour.sort(key=lambda t: TOUR_ORDER.index(t[0]) if t[0] in TOUR_ORDER else 99)
    capa = capa_rows(capas)
    sections = [('État', kv_lines(head)), ('Caractéristiques', kv_lines(caracs)), ('Durée du tour', kv_lines(tour)),
                ('Compétences', kv_lines(capa['Compétence'], maxw=50)), ('Sortilèges', kv_lines(capa['Sortilège'], maxw=50))]
    dates = sources_footer(sources)
    budget = 5800 - len(embed) - sum(len(d) + 1 for d in dates)
    for name, block_lines in sections:
        for i, block in enumerate(code_blocks(block_lines)):
            fname = name if i == 0 else name + ' (suite)'
            if len(embed.fields) >= 25 or len(block) + len(fname) > budget:
                break
            embed.add_field(name=fname, value=block, inline=False)
            budget -= len(block) + len(fname)
    if dates:
        embed.set_footer(text='\n'.join(dates)[:2048])
    return embed

async def autocomplete_troll(interaction: discord.Interaction, current: str):
    current = current.strip()
    if len(current) < 2:
        return []
    try:
        rows = await run_db(db_search_trolls, interaction.channel_id, current)
    except Exception:
        log('exception dans l\'auto-complétion des trõlls', err=True)
        traceback.print_exc()
        return []
    return [app_commands.Choice(name=(nom + ' (' + str(tid) + ') · ' + (race or '?') + ' ' + str(niv or '?'))[:100], value=str(tid))
            for tid, nom, race, niv in rows]

@sciz_group.command(name='troll', description='Fiche d\'un trõll connu de la coterie de ce salon')
@app_commands.describe(troll='Nom ou numéro : commencez à taper, puis choisissez dans la liste')
@app_commands.autocomplete(troll=autocomplete_troll)
async def slash_troll(interaction: discord.Interaction, troll: str):
    await interaction.response.defer(thinking=True)
    troll = troll.strip()
    if not troll.isdigit():
        # Nom tapé sans choisir dans la liste : accepté s'il ne désigne qu'un trõll
        rows = await run_db(db_search_trolls, interaction.channel_id, troll)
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
        await interaction.followup.send('La coterie de ce salon ne connaît pas le trõll ' + troll + '.', ephemeral=True)
        return
    log('command PROCESSED from discord /sciz troll ' + troll)
    await interaction.followup.send(embed=troll_embed(*res))

def _hm(d, now):
    """« 18h35 » aujourd'hui, « 15/12 18h35 » un autre jour."""
    if d is None:
        return '?'
    return d.strftime('%Hh%M') if d.date() == now.date() else d.strftime('%d/%m %Hh%M')

def _minutes(m):
    sign = '-' if m < 0 else '+'
    m = abs(int(m))
    return '%s%dh%02d' % (sign, m // 60, m % 60)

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

NAME_W = 16   # largeur maximale du nom dans le tableau de la coterie

def coterie_table(rows, now):
    """Tableau aligné : Trõll, n°, PA, DLA, suivante, PV (+ pastille) ; puis, indentés,
    fatigue, concentration, états, BM actuels et du prochain tour."""
    cells = []
    for r in rows:
        dla = 'à activer' if r['dla_passed'] else _hm(r['dla'], now)
        nxt = ('~' + _hm(r['dla_next'], now)) if r['dla_next'] else ''
        pv = (str(r['pdv']) + '/' + (str(r['pdv_max']) if r['pdv_max'] else '?')) if r['pdv'] is not None else '?'
        pa = str(r['pa']) if r['pa'] is not None else '?'
        cells.append([_cut(r['nom'], NAME_W), str(r['id']), pa, dla, nxt, pv])
    head = ['Trõll', 'N°', 'PA', 'DLA', 'Suivante', 'PV']
    widths = [max(_w(c[i]) for c in cells + [head]) for i in range(len(head))]
    right = (False, True, True, False, False, True)
    fmt = lambda c: '  '.join(_pad(v, widths[i], right[i]) for i, v in enumerate(c))
    fmt_bm = lambda items: ' · '.join(label + ' ' + value for label, value in items) or 'aucun'
    lines = [fmt(head).rstrip()]
    for r, c in zip(rows, cells):
        lines.append(fmt(c) + ' ' + _pv_mark(r['pdv'], r['pdv_max']))
        extra = []
        if r['fatigue']:
            extra.append('Fatigue ' + str(r['fatigue']))
        if r['concentration']:
            extra.append('Conc. ' + str(r['concentration']) + ' %')
        extra += r['states'] or []
        if extra:
            lines.append('  ' + ' · '.join(extra))
        cur, nxt_bm = troll_lookup.bm_totals(r)
        if cur or nxt_bm:
            lines.append('  BM            ' + fmt_bm(cur))
            if nxt_bm != cur:
                lines.append('  Prochain tour ' + fmt_bm(nxt_bm))
    return lines

def _group_bms(bms):
    """Regroupe les BM identiques (« Aiguillon Empoisonné ×8 ») en gardant l'ordre."""
    grouped = {}
    for b in bms:
        key = (b.get('nom'), b.get('effets'), b.get('tours'), b.get('duree'))
        grouped.setdefault(key, [b, 0])[1] += 1
    return [(b, n) for b, n in grouped.values()]

def bm_text(b, n=1):
    effets = re.sub(r'\s*\|\s*', ', ', (b.get('effets') or '').strip())
    effets = re.sub(r'\s*:\s*', ' ', effets)
    duree = (str(b['tours']) + ' t.') if b.get('tours') is not None else (b.get('duree') or '')
    return (b.get('nom') or '?') + (' ×' + str(n) if n > 1 else '') + (' (' + effets + ')' if effets else '') + (' ' + duree if duree else '')

def _day(d, now):
    return d.strftime('%d/%m') if d.year == now.year else d.strftime('%d/%m/%Y')

def coterie_embeds(nom, rows, hidden):
    """Encarts de l'état de la coterie : un tableau aligné par rubrique, découpé pour rester
    dans les limites de Discord (4 096 caractères par description)."""
    now = datetime.datetime.now()
    parts = []   # (titre en gras, bloc de code)
    for title, sel in (('Peuvent jouer maintenant', [r for r in rows if r['can_play']]),
                       ('Prochaines DLA', [r for r in rows if not r['can_play'] and not r['stale']])):
        if sel:
            blocks = code_blocks(coterie_table(sel, now), limit=3800)
            parts += [('**' + title + '**' + (' (suite)' if i else ''), blk) for i, blk in enumerate(blocks)]
    stale = [r for r in rows if r['stale']]
    if stale:
        parts.append(('**Profil trop ancien** : ' + ', '.join(
            r['nom'] + ' (' + (_day(r['sp4'], now) if r['sp4'] else '?') + ')' for r in stale), ''))
    if not parts:
        parts.append(('Aucun membre ne partage son profil dans cette coterie.', ''))
    chunks, cur = [], ''
    for title, blk in parts:
        piece = title + ('\n' + blk if blk else '')
        if cur and len(cur) + len(piece) + 1 > 4000:
            chunks.append(cur)
            cur = ''
        cur += ('\n' if cur else '') + piece[:4000]
    chunks.append(cur)
    embeds = [discord.Embed(title=nom + (' (suite)' if i else ''), description=c, color=0x8b5a2b) for i, c in enumerate(chunks)]
    if hidden:
        embeds[-1].set_footer(text=('Profil non partagé : ' + ', '.join(h['nom'] for h in hidden))[:2048])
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

@sciz_group.command(name='coterie', description='Qui peut jouer et quand : PA, DLA, PV et état des membres de la coterie')
async def slash_coterie(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)
    try:
        res = await run_db(db_coterie_status, interaction.channel_id)
    except Exception:
        log('exception dans /sciz coterie', err=True)
        traceback.print_exc()
        await interaction.followup.send('Erreur à la lecture de la coterie.', ephemeral=True)
        return
    if res is False:
        await interaction.followup.send('Ce salon n\'est associé à aucune coterie : utilisez d\'abord /sciz register.', ephemeral=True)
        return
    embeds = [e for nom, rows, hidden in res for e in coterie_embeds(nom, rows, hidden)]
    log('command PROCESSED from discord /sciz coterie')
    for group in group_embeds(embeds):
        await interaction.followup.send(embeds=group)

@sciz_group.command(name='ping', description='Vérifier que SCIZ répond')
async def slash_ping(interaction: discord.Interaction):
    log('command PROCESSED from discord /sciz ping')
    await interaction.response.send_message('pong', ephemeral=True)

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


# MAIN
if __name__ == '__main__':
    # Config
    with codecs.open(CONF_FILE, 'r', DEFAULT_CHARSET) as fp:
        conf = yaml.safe_load(fp)
        sg.confDiscord = conf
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
