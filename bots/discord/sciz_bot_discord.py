#!/usr/bin/env python3
#coding: utf-8

# Bot Discord SCIZ
# Lancement : depuis ce dossier, avec PYTHONPATH=/sciz (voir README.md)

# IMPORTS
from modules.sql_helper import SqlHelper
import modules.globals as sg
import io
import time
from modules.requester import Requester
from modules.notifier import Notifier
import modules.troll_lookup as troll_lookup
import modules.calendrier as calendrier
import modules.recap as recap
import modules.sante as sante
import modules.commandes as commandes
import modules.echos as echos
import modules.alertes as alertes
import modules.couleurs as couleurs
from modules.fiches import bestiaire_embed, mob_embed, troll_embed
from classes.coterie import Coterie
from classes.coterie_hook import Hook
from classes.event import Event
from classes.event_cdm import cdmEvent
from classes.event_aa import aaEvent
from classes.event_battle import battleEvent
from classes.being_mob import Mob
from classes.being_mob_private import MobPrivate
from classes.being_troll_private import TrollPrivate
from classes.being_mob_meta import MetaMob
from sqlalchemy import sql, asc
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
def fiche_embed(md_head, text, colour):
    """CdM et AA en fiche, comme /sciz bestiaire : 1re ligne en description, une caractéristique par champ."""
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    embed = discord.Embed(description=md_head[:4096], colour=colour)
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
    """Carte colorée selon modules/couleurs.py, épées ou bouclier devant l'icône de l'action ; CdM et AA en fiche."""
    color, sens = couleurs.classer(event)
    icones = event.icons()
    if sens:   # l'attaque simple a déjà ces icônes : pas deux fois
        icones = [sens] + [i for i in icones if i not in (couleurs.EPEES, couleurs.BOUCLIER)]
    md = (''.join(EMOJIS.get(emoji_name(i), '') for i in icones) + ' ' + commandes.notif_markdown(event, text)).lstrip()
    if isinstance(event, (cdmEvent, aaEvent)):
        return {'embed': fiche_embed(md.split('\n', 1)[0], text, color)}
    if len(md) > 4096:   # effet de zone sur des dizaines de cibles : sans les liens, pour toutes les garder
        md = re.sub(r'\(\[(\d+)\]\(<[^>]*>\)\)', r'(\1)', md)
    return {'embed': discord.Embed(description=md[:4096], colour=color)}

def alerte_embed(event, alerte):
    """Carte de l'alerte de cet événement"""
    icone = EMOJIS.get(emoji_name('alerte.png'), '')
    return discord.Embed(description=(icone + ' **Alerte** : ' + commandes.notif_markdown(event, alerte)).strip()[:1500], colour=couleurs.ROUGE)

EVERYONE = {'content': '@everyone', 'allowed_mentions': discord.AllowedMentions(everyone=True)}

def mentions(everyone, comptes):
    """Arguments du message qui prévient tout le salon et ces comptes Discord, eux seuls"""
    if not comptes:
        return EVERYONE if everyone else {}
    return {'content': ' '.join((['@everyone'] if everyone else []) + ['<@%s>' % c for c in comptes]),
            'allowed_mentions': discord.AllowedMentions(everyone=everyone, users=[discord.Object(int(c)) for c in comptes], roles=False)}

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
    reglages = coterie.alertes
    comptes = echos.comptes_discord(partages) if events else {}
    for event in events:
        if event.owner_id in users_id_propagation:
            text = sg.no.stringify(event, sg.no.format_for(hook.type), membres=users_id)
            if coterie.masque(event, text, hook.id, partages=partages):
                info['events'].append({'id': event.id, 'message': None, 'skip': True})
                continue
            payload = notif_payload(event, text) if text and text.strip() else None
            cles, alerte = alertes.dites(event, hook, reglages, set(partages))
            info['events'].append({'id': event.id, 'message': text, 'everyone': any(coterie.message_everyone(k) for k in cles), 'mentions': echos.mentionnes(event, cles, comptes), 'skip': False,
                                   'embeds': ([payload['embed']] if payload else []) + ([alerte_embed(event, alerte)] if alerte else [])})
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

def salon(func, channel_id, *args):
    """Une réponse de modules/commandes.py pour les hooks de ce salon (plusieurs coteries peuvent le partager)"""
    return func(sg.db.session.query(Hook).filter(Hook.channel_id == str(channel_id), Hook.type == HOOK_TYPE).order_by(Hook.id).all(), *args)

class Partage(discord.ui.View):
    """Bouton « Partager au salon » sous une réponse privée : la republie pour tout le salon, une seule fois."""
    def __init__(self, messages, pings=()):
        super().__init__(timeout=14 * 60)   # Discord ne laisse plus modifier la réponse après 15 min : le bouton est retiré avant
        self.messages, self.pings, self.reponse, self.partage = messages, pings, None, False

    @discord.ui.button(label='Partager au salon', style=discord.ButtonStyle.secondary)
    async def partager(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.partage:   # double clic
            await interaction.response.defer()
            return
        self.partage, button.disabled, button.label = True, True, 'Partagé au salon'
        await interaction.response.edit_message(view=self)
        self.stop()
        auteur = '-# Partagé par ' + discord.utils.escape_markdown(interaction.user.display_name) + ''.join(' <@%s>' % c for c in self.pings)
        permis = discord.AllowedMentions(everyone=False, roles=False, users=[discord.Object(int(c)) for c in self.pings])
        for i, m in enumerate(self.messages()):
            await interaction.followup.send(content=auteur if i == 0 else None, allowed_mentions=permis, **m)

    async def on_timeout(self):
        try:
            await self.reponse.edit(view=None)
        except discord.HTTPException:   # réponse déjà fermée par l'utilisateur
            pass

    async def on_error(self, interaction, error, item):
        log('erreur au partage : ' + repr(error), err=True)
        try:
            await interaction.followup.send('Erreur au partage dans le salon.', ephemeral=True)
        except discord.HTTPException:
            pass

async def repond(interaction, messages, pings=()):
    """Répond en privé à une commande déjà différée ; messages() rend les arguments de chaque message (rappelé au partage :
    un fichier joint ne s'envoie qu'une fois). pings : comptes prévenus au partage. Le bouton est sous le dernier et partage le tout."""
    envois, vue = messages(), Partage(messages, pings)
    for m in envois[:-1]:
        await interaction.followup.send(ephemeral=True, **m)
    vue.reponse = await interaction.followup.send(ephemeral=True, wait=True, view=vue, **envois[-1])

async def send_fiche(interaction, embed, being_id, n):
    """Envoie la fiche, suivie des n derniers événements. Leur échec n'empêche pas la fiche."""
    embeds = [embed]
    if n:
        try:
            embeds.append(commandes.last_events_embed(await run_db(salon, commandes.last_events, interaction.channel_id, being_id, n)))
        except Exception:
            log('exception dans les derniers événements de ' + str(being_id), err=True)
            traceback.print_exc()
    await repond(interaction, lambda: [{'embeds': embeds}])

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
            if event['embeds']:   # la notification et ses alertes dans un seul message
                await channel.send(embeds=event['embeds'], **mentions(event['everyone'], event['mentions']))
                n_sent += 1
                REFUS.pop(info['channel_id'], None)
            elif message is None:
                n_none += 1
            else:
                n_empty += 1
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
    salons = {}   # salon -> avec @everyone (demandé par au moins une de ses coteries)
    for c, coterie in rows:
        if coterie.message_actif('calendrier'):
            salons[c] = salons.get(c, False) or coterie.message_everyone('calendrier')
    return salons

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
    return [('miaou:%d' % i, jwt, coterie.message_everyone('calendrier')) for i, jwt, coterie in rows if coterie.message_actif('calendrier')]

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
    salons = {c: tous for c, tous in (await run_db(db_salons_calendrier)).items() if c not in envoyes}
    miaou = [m for m in await run_db(db_miaou_calendrier) if m[0] not in envoyes]
    if not salons and not miaou:
        return
    icone, texte = msg
    # shortcut: juste après un redémarrage les icônes peuvent ne pas être prêtes, le message part alors sans
    embed = discord.Embed(description=(EMOJIS.get(emoji_name('jour-' + icone + '.png'), '') + ' ' + texte).strip(), colour=couleurs.GRIS)
    n = 0
    for c, tous in salons.items():
        channel, problem = await resolve_channel(c)
        if problem == 'transient':
            continue
        if channel is not None:
            try:
                await channel.send(embed=embed, **(EVERYONE if tous else {}))
                n += 1
            except (discord.NotFound, discord.Forbidden):
                pass   # salon fermé à SCIZ : on n'insiste pas aujourd'hui
            except discord.HTTPException:
                continue   # nouvel essai à la prochaine minute
        envoyes.add(c)
        note_envoyes(jour, envoyes)
    m = 0
    for k, jwt, tous in miaou:
        try:
            await asyncio.to_thread(pousse_miaou, jwt, ('@room ' if tous else '') + texte)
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
    await interaction.response.defer(ephemeral=True, thinking=True)
    await repond(interaction, lambda: [{'embed': discord.Embed(description=texte, colour=commandes.COLOR_FICHE)}])

@sciz_group.command(name='unregister', description='Ne plus recevoir les notifications SCIZ dans ce salon')
@app_commands.checks.has_permissions(manage_channels=True)
async def slash_unregister(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)   # réponse publique : le salon doit savoir qu'il ne reçoit plus rien
    await interaction.followup.send(await do_unregister(interaction.channel_id))

async def autocomplete_monstre(interaction: discord.Interaction, current: str):
    if len(current.strip()) < 2:
        return []
    try:
        names = await run_ac(commandes.search_mobs, current)
    except Exception:
        log('exception dans l\'auto-complétion du bestiaire', err=True)
        traceback.print_exc()
        return []
    return [app_commands.Choice(name=n[:100], value=n[:100]) for n in names[:AUTOCOMPLETE_MAX]]

@sciz_group.command(name='bestiaire', description='Fiche consolidée d\'un monstre, à partir des CdM partagées')
@app_commands.describe(monstre='Commencez à taper le nom, puis choisissez dans la liste')
@app_commands.autocomplete(monstre=autocomplete_monstre)
async def slash_bestiaire(interaction: discord.Interaction, monstre: str):
    await interaction.response.defer(ephemeral=True, thinking=True)
    mob = commandes.parse_mob(monstre)
    if mob is None:
        # Texte tapé sans choisir dans la liste : on accepte s'il ne désigne qu'un monstre
        names = await run_db(commandes.search_mobs, monstre)
        if len(names) == 1:
            mob = commandes.parse_mob(names[0])
        else:
            await interaction.followup.send('Monstre introuvable : commencez à taper son nom et choisissez-le dans la liste.'
                                            if not names else 'Plusieurs monstres correspondent : choisissez-le dans la liste.', ephemeral=True)
            return
    try:
        text = await run_db(sg.req.bestiaire, *mob)
    except Exception:
        log('exception dans le bestiaire pour ' + monstre, err=True)
        traceback.print_exc()
        await interaction.followup.send('Erreur à la lecture du bestiaire.', ephemeral=True)
        return
    log('command PROCESSED from discord /sciz bestiaire ' + monstre)
    if 'Basé sur 0 CDM' in text:
        await interaction.followup.send('Aucune CdM connue pour ' + monstre + '.', ephemeral=True)
        return
    await repond(interaction, lambda: [{'embed': bestiaire_embed(text)}])

async def autocomplete_troll(interaction: discord.Interaction, current: str):
    current = current.strip()
    if len(current) < 2:
        return []
    try:
        rows = await run_ac(troll_lookup.search_trolls, current, AUTOCOMPLETE_MAX)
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
    await interaction.response.defer(ephemeral=True, thinking=True)
    troll = troll.strip()
    if not troll.isdigit():
        # Nom tapé sans choisir dans la liste : accepté s'il ne désigne qu'un trõll
        rows = await run_db(troll_lookup.search_trolls, troll, AUTOCOMPLETE_MAX)
        exact = [r for r in rows if (r[1] or '').lower() == troll.lower()]
        rows = exact or rows
        if len(rows) != 1:
            await interaction.followup.send('Trõll introuvable : commencez à taper son nom et choisissez-le dans la liste.'
                                            if not rows else 'Plusieurs trõlls correspondent : choisissez-le dans la liste.', ephemeral=True)
            return
        troll = str(rows[0][0])
    try:
        res = await run_db(salon, commandes.troll_fiche, interaction.channel_id, int(troll))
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

async def autocomplete_mob(interaction: discord.Interaction, current: str):
    try:
        rows = await run_ac(salon, commandes.mob_choices, interaction.channel_id, current.strip())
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
    await interaction.response.defer(ephemeral=True, thinking=True)
    monstre = monstre.strip()
    if not monstre.isdigit():
        rows = await run_db(salon, commandes.mob_choices, interaction.channel_id, monstre)
        if len(rows) != 1:
            await interaction.followup.send('Monstre introuvable : commencez à taper son nom ou son numéro et choisissez-le dans la liste.'
                                            if not rows else 'Plusieurs monstres correspondent : choisissez-le dans la liste.', ephemeral=True)
            return
        monstre = str(rows[0][0])
    try:
        f = await run_db(salon, commandes.mob_fiche, interaction.channel_id, int(monstre))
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

async def send_etat(interaction, commande, build, lit=commandes.coterie_status):
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        res = await run_db(salon, lit, interaction.channel_id)
    except Exception:
        log('exception dans /sciz ' + commande, err=True)
        traceback.print_exc()
        await interaction.followup.send('Erreur à la lecture de la coterie.', ephemeral=True)
        return
    if res is False:
        await interaction.followup.send('Ce salon n\'est associé à aucune coterie : utilisez d\'abord /sciz register.', ephemeral=True)
        return
    embeds = [e for nom, rows, hidden in res for e in commandes.etat_embeds(nom, rows, hidden, build)]
    log('command PROCESSED from discord /sciz ' + commande)
    groupes = group_embeds(embeds)
    await repond(interaction, lambda: [{'embeds': g} for g in groupes])

@sciz_group.command(name='dla', description='Qui peut jouer : PA jouables et DLA des membres de la coterie')
async def slash_dla(interaction: discord.Interaction):
    await send_etat(interaction, 'dla', commandes.dla_lines)

@sciz_group.command(name='pv', description='PV des membres de la coterie et estimation à la réactivation')
async def slash_pv(interaction: discord.Interaction):
    await send_etat(interaction, 'pv', commandes.pv_lines)

@sciz_group.command(name='status', description='État, concentration, fatigue et malus des membres de la coterie')
async def slash_status(interaction: discord.Interaction):
    await send_etat(interaction, 'status', commandes.status_lines)

@sciz_group.command(name='debug', description='Membres dont les mails, les appels MountyHall ou les partages posent problème')
async def slash_debug(interaction: discord.Interaction):
    await send_etat(interaction, 'debug', lambda rows, now: (sante.lignes(rows, now), []) if rows else ([], []), commandes.coterie_sante)

async def autocomplete_event(interaction: discord.Interaction, current: str):
    try:
        rows = await run_ac(salon, commandes.event_choices, interaction.channel_id, current.strip())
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
    await interaction.response.defer(ephemeral=True, thinking=True)
    qui = qui.strip()
    if not qui.isdigit():
        rows = await run_db(salon, commandes.event_choices, interaction.channel_id, qui)
        if len(rows) != 1:
            await interaction.followup.send('Introuvable : commencez à taper un nom ou un numéro et choisissez dans la liste.'
                                            if not rows else 'Plusieurs correspondent : choisissez dans la liste.', ephemeral=True)
            return
        qui = str(rows[0][0])
    try:
        res = await run_db(salon, commandes.events, interaction.channel_id, int(qui), nombre, filtre)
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
    await repond(interaction, lambda: [{'embed': commandes.last_events_embed(lines, titre[:256], vide)}])

@sciz_group.command(name='recap', description='Bilan des PV d\'un trõll ou d\'un monstre, d\'après les événements de la coterie de ce salon')
@app_commands.describe(qui='Trõlls et monstres des derniers événements de la coterie, ou tapez un nom ou un numéro')
@app_commands.autocomplete(qui=autocomplete_event)
async def slash_recap(interaction: discord.Interaction, qui: str):
    await interaction.response.defer(ephemeral=True, thinking=True)
    qui = qui.strip()
    if not qui.isdigit():
        rows = await run_db(salon, commandes.event_choices, interaction.channel_id, qui)
        if len(rows) != 1:
            await interaction.followup.send('Introuvable : commencez à taper un nom ou un numéro et choisissez dans la liste.'
                                            if not rows else 'Plusieurs correspondent : choisissez dans la liste.', ephemeral=True)
            return
        qui = str(rows[0][0])
    try:
        r = await run_db(salon, commandes.bilan, interaction.channel_id, int(qui))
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
    carte = commandes.recap_embed(r)
    await repond(interaction, lambda: [{'embed': carte}])

def echos_messages(res):
    """Arguments des messages : une carte par écho, ses images en pièces jointes"""
    messages, embeds, fichiers, taille = [], [], [], 0
    for nom, _, liste in res:
        for e in liste:
            texte = e['texte'] if len(e['texte']) <= 3000 else e['texte'][:2990] + '…'
            pied = '-# Pour : ' + discord.utils.escape_markdown(e['pour'][:300]) + (' | privé' if e['prive'] else '') \
                + (e['expiration'].strftime(' | jusqu\'au %d/%m à %Hh%M') if e['expiration'] else '')
            # Adresse propre à chaque écho : Discord fusionne les cartes d'un message qui ont la même
            carte = discord.Embed(title=('%s | %s' % (discord.utils.escape_markdown(e['titre']), nom))[:256], url='https://www.sciz.fr/echos?echo=%d' % e['id'], description=texte + '\n' + pied, colour=commandes.COLOR_FICHE)
            images = e['images'][:4]
            # Limites de Discord : 10 cartes et 6000 caractères par message
            if embeds and (len(embeds) + max(1, len(images)) > 10 or taille + len(carte) > 5800):
                messages.append({'embeds': embeds, 'files': fichiers})
                embeds, fichiers, taille = [], [], 0
            embeds.append(carte)
            taille += len(carte)
            for i, (genre, octets) in enumerate(images):
                if i:
                    embeds.append(discord.Embed(colour=commandes.COLOR_FICHE))
                nom_image = 'echo%d.%s' % (len(fichiers), genre)
                fichiers.append(discord.File(io.BytesIO(octets), nom_image))
                embeds[-1].set_image(url='attachment://' + nom_image)
    if embeds:
        messages.append({'embeds': embeds, 'files': fichiers})
    return messages

@sciz_group.command(name='echos', description='Vos échos : les consignes des admins de la coterie, par priorité')
async def slash_echos(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        res = await run_db(salon, commandes.lit_echos, interaction.channel_id, interaction.user.id)
    except Exception:
        log('exception dans /sciz echos', err=True)
        traceback.print_exc()
        await interaction.followup.send('Erreur à la lecture des échos.', ephemeral=True)
        return
    if res is False:
        await interaction.followup.send('Ce salon n\'est associé à aucune coterie : utilisez d\'abord /sciz register.', ephemeral=True)
        return
    log('command PROCESSED from discord /sciz echos')
    aide = '' if res[0][1] else 'Seuls les échos publics sont affichés. Pour voir aussi les vôtres, liez votre trõll : sciz.fr > Profil > Discord.'
    if not any(liste for _, _, liste in res):
        await interaction.followup.send(('Aucun écho pour le moment. ' + aide).strip(), ephemeral=True)
        return
    if any(e['prive'] for _, _, liste in res for e in liste):   # pas de bouton « Partager au salon » sous un écho privé
        for m in echos_messages(res):
            await interaction.followup.send(ephemeral=True, **m)
    else:
        await repond(interaction, lambda: echos_messages(res), sorted({k for _, _, liste in res for e in liste for k in e['pings']}))
    if aide:
        await interaction.followup.send(aide, ephemeral=True)

@sciz_group.command(name='link', description='Lier votre compte Discord à votre trõll')
@app_commands.describe(code='Code affiché sur sciz.fr > Profil > Discord')
async def slash_link(interaction: discord.Interaction, code: str):
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        nom = await run_db(echos.lie_discord, code, interaction.user.id, interaction.user.name)
    except Exception:
        log('exception dans /sciz link', err=True)
        traceback.print_exc()
        await interaction.followup.send('Erreur : compte non lié.', ephemeral=True)
        return
    log('command PROCESSED from discord /sciz link')
    await interaction.followup.send('Votre compte Discord est lié à **%s**.' % discord.utils.escape_markdown(nom) if nom else
                                    'Code incorrect ou périmé (%d minutes) : prenez-en un nouveau sur sciz.fr > Profil > Discord.' % echos.CODE_MINUTES, ephemeral=True)

# Réponse de /sciz ping : en image, car un dessin en texte se replie sur téléphone
PING_IMAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ping.png')

@sciz_group.command(name='ping', description='Vérifier que SCIZ répond')
async def slash_ping(interaction: discord.Interaction):
    log('command PROCESSED from discord /sciz ping')
    await interaction.response.defer(ephemeral=True, thinking=True)
    await repond(interaction, lambda: [{'file': discord.File(PING_IMAGE, description='La chauve-souris SCIZ dit pong')}])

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
