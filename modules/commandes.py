#!/usr/bin/env python3
#coding: utf-8
#
# Réponses aux commandes /sciz, communes au bot Discord et à Miaou (modules/miaou.py).
# hooks : ceux du salon qui pose la question ; False en retour s'il n'est associé à aucune coterie.

from classes.being import Being
from classes.event import Event
from classes.event_aa import aaEvent
from classes.event_cdm import cdmEvent
from classes.event_tresor import tresorEvent
from modules import echos, fiches, mob_lookup, recap, sante, troll_lookup
from modules.sql_helper import unaccent
from sqlalchemy import or_, sql
import datetime, re
import discord
import modules.globals as sg

COLOR_FICHE = 0x8c2f39     # réponses aux commandes /sciz
COLOR_AUTRE = 0x95a5a6
CHOIX_MAX = 25             # limite Discord des propositions d'auto-complétion

# Réponse de ping, là où un texte à chasse fixe tient en largeur ; Discord l'envoie en image (bots/discord/ping.png)
PING = r'''                                           .--------.
                                           |  pong  |
                                           '-. .----'
                         *            *      |/
                        *###        ###*
                **     +##+##      ##+##+     **
           *######*     ##=*#**##**#*=##     *######*
         ###*+=-+##     *#####****#####*     ##+-=+*###
      +##*+--==--+##*    +##*+=--=+*##+    *##+--==--+*##+
     ###+--+##%*=-=*##*  *#*-*#==#*-*#*  *##*=-=*%##+--+###
   +##+--+#%#+*%#+--=*#####*--------*#####*=--+#%*+#%#+--+##+
  +##=---**+---=*%#*=--=+##*--------*##+=--=*#%*=---+**---=##+
 +##*+++=----=---=*###+--*%*--------*%*--+###*=---=----=+++*##+
 *########*=--------=++--*%*--------*%*--++=--------=*########*
         *##*======------+#+--------*%*------======*##*
           *########**+=------------*%*--=+**########*
                    *###*=---======-*%**###*
                       *##++#######*####*
                         ###*      *###
                          *          *'''

def coteries_de(hooks):
    return [h.coterie for h in hooks if h.coterie is not None]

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

def search_mobs(text):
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

def parse_mob(value):
    """« Nom [Âge] » -> (nom, âge), sinon None."""
    m = re.match(r'^\s*(.+?)\s*\[([^\]]+)\]\s*$', value or '')
    return (m.group(1), m.group(2)) if m else None

def troll_fiche(hooks, troll_id):
    """(texte, blason, lien) de la fiche, ou None si aucune coterie du salon ne connaît ce trõll ;
    False si le salon n'est associé à aucune coterie."""
    coteries = coteries_de(hooks)
    if not coteries:
        return False
    for coterie in coteries:
        text, troll, capas, sources = troll_lookup.troll_fiche(coterie, troll_id)
        if text:
            return text, (troll.blason_uri or None), troll.link, capas, sources, troll_lookup.statut_troll(coterie, troll_id)
    return None

LAST_EVENTS_DAYS = 90
FILTRE_LOT, FILTRE_MAX = 300, 3000   # /sciz event avec un filtre de texte : candidats lus par paquet, et en tout

def bilan(hooks, being_id):
    """Bilan des PV pour /sciz recap (dict), None si personne de la coterie ne le connaît ; False sans coterie."""
    hooks = [h for h in hooks if h.coterie is not None]
    if not hooks:
        return False
    ligne = lambda statut, now: next(iter(pv_lines([statut], now)[0]), None)
    return next((r for r in (recap.bilan_pv(h, being_id, ligne_membre=ligne) for h in hooks) if r is not None), None)

def last_events(hooks, being_id, n, filtre=None):
    """Les n derniers événements (Markdown, du plus récent au plus ancien) où figure ce trõll ou ce monstre,
    sur LAST_EVENTS_DAYS jours ; avec un filtre, seulement ceux dont le texte contient chacun de ses mots. Mêmes règles que les notifications : membres qui diffusent vers les
    intégrations, filtres de partage appliqués."""
    s = sg.db.session
    since = datetime.datetime.now() - datetime.timedelta(days=LAST_EVENTS_DAYS)
    query = recap.being_events_sql(being_id)
    mots = [w for w in (sg.flatten(p) for p in re.split(r'\W+', filtre or '')) if w]
    found = {}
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
                text = sg.no.stringify(event, sg.no.format_for(hook.type), regroupe=not event.ligne_seule(being_id), membres=members)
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

def event_choices(hooks, text):
    """Propositions pour /sciz event : trõlls et monstres des derniers événements de la coterie, du plus récent au
    plus ancien, filtrés par le texte tapé ; puis les autres trõlls (et un monstre au numéro complet) qui correspondent."""
    seen, out = set(), []
    def ajoute(rows):
        for r in rows:
            if r[0] not in seen:
                seen.add(r[0]); out.append(r[:3] if Being.is_mob(r[0]) else (r[0], r[1], None))
    words = [w for w in (sg.flatten(p) for p in re.split(r'\W+', text or '')) if w]
    for c in coteries_de(hooks):
        rows = mob_lookup.recent_beings(c, 1000 if text else CHOIX_MAX)
        if text.isdigit():
            rows = [r for r in rows if str(r[0]).startswith(text)]
        elif words:
            rows = [r for r in rows if all(w in sg.flatten((r[1] or '') + ' ' + (r[2] or '')) for w in words)]
        ajoute(rows)
        if text:
            ajoute(mob_lookup.search_mobs(c, text, CHOIX_MAX))
    if text and len(out) < CHOIX_MAX:
        ajoute(troll_lookup.search_trolls(text, CHOIX_MAX))
    return out[:CHOIX_MAX]

def events(hooks, being_id, n, filtre):
    """(nom, lignes) pour /sciz event, False si le salon n'est associé à aucune coterie"""
    if not coteries_de(hooks):
        return False
    being = sg.db.session.get(Being, being_id)
    return (being.nom if being is not None and being.nom else 'n° %d' % being_id), last_events(hooks, being_id, n, filtre)

def mob_choices(hooks, text):
    """Propositions pour /sciz mob : derniers monstres de la coterie si rien n'est tapé, sinon recherche."""
    coteries = coteries_de(hooks)
    if not coteries:
        return []
    seen, out = set(), []
    for c in coteries:
        for r in (mob_lookup.search_mobs(c, text, CHOIX_MAX) if text else mob_lookup.recent_mobs(c, CHOIX_MAX)):
            if r[0] not in seen:
                seen.add(r[0]); out.append(r)
    return out[:CHOIX_MAX]

def mob_fiche(hooks, mob_id):
    """Fiche du monstre (dict) d'après la première coterie du salon qui le connaît, None sinon ;
    False si le salon n'est associé à aucune coterie."""
    coteries = coteries_de(hooks)
    if not coteries:
        return False
    for c in coteries:
        f = fiches.mob(c, mob_id)
        if f:
            return f
    return None

def coterie_status(hooks):
    """[(nom de la coterie, lignes, membres sans profil partagé)] pour les coteries du salon ;
    False si le salon n'est associé à aucune coterie."""
    coteries = coteries_de(hooks)
    if not coteries:
        return False
    return [(c.nom,) + troll_lookup.coterie_status(c) for c in coteries]

def coterie_sante(hooks):
    coteries = coteries_de(hooks)
    if not coteries:
        return False
    return [(c.nom, [dict(m, nom=discord.utils.escape_markdown(m['nom'])) for m in sante.membres(c)], []) for c in coteries]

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

def _recents(rows, now):
    """(membres à afficher, profils trop anciens : DLA inconnue, ou reportée depuis plus de troll_lookup.REPORT_MAX)"""
    recent = lambda r: troll_lookup.recente(r, now)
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

def pv_lines(rows, now):
    """/sciz pv : PV, régénération et PV à la réactivation. Pastille et ordre : le plus bas des PV actuels et du pire cas à
    la réactivation, du plus menacé au moins blessé ; pastille noire si le pire cas tue. Puis REG et PV des troll_lookup.PV_TOURS
    activations suivantes, à chaque changement (« T+2 PV -58 »), s'il y a une perte de PV ou un malus de REG. « Full » : au maximum, encore au maximum après la
    réactivation dans le pire cas, et sans perte de PV aux suivantes. Renvoie (lignes, notes)."""
    shown, old = _recents(rows, now)
    out, full = [], []
    for r in shown:
        d = troll_lookup.menace(r)
        (reg, pv), suite, lo, hi, bas, mort = d['tours'][0][:2], d['suite'], d['lo'], d['hi'], d['bas'], d['mort']
        p, m = r['pdv'], r['pdv_max']
        if d['plein']:
            full.append(r)
            continue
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
        statut = troll_lookup.statut(r)
        if statut:
            lines.append(r['nom'] + ' (' + str(r['id']) + ') : ' + statut)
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

def recap_embed(r):
    """Carte de /sciz recap : PV restants d'abord, prochaine réactivation, puis les faits depuis la première blessure."""
    now = datetime.datetime.now()
    abr = (sg.format or {}).get(sg.CONF_FORMAT_ABREVIATIONS) or {}
    out = recap.resume(r, now)
    lignes = ['`%s` %s' % (recap.heure(t, now), sg.no.abbreviate(texte, abr)) for t, texte in reversed(r['lignes'])]   # les plus récents en haut
    corps = []
    for l in lignes:
        if sum(len(x) + 1 for x in corps) + len(l) > 3300:
            break
        corps.append(l)
    if len(corps) < len(lignes):
        corps.append('… %d plus ancien(s)' % (len(lignes) - len(corps)))
    return discord.Embed(title=('Recap : ' + r['nom'])[:256], url=r['lien'] or None,
                         description='\n'.join(out + ([''] + corps if corps else [])), colour=COLOR_FICHE)

def lit_echos(hooks, discord_id=None, trolls=()):
    """[(coterie, compte lié, [écho])] du salon ; False s'il n'est associé à aucune coterie. Les affiche comme lus.
    trolls : ceux du demandeur quand ce n'est pas un compte Discord ; à l'appelant de les marquer lus une fois affichés."""
    coteries = coteries_de(hooks)
    if not coteries:
        return False
    lies = echos.trolls_discord(discord_id) if discord_id else trolls
    out = []
    for c in coteries:
        noms = {p.user_id: p.user.troll.nom or str(p.user_id) for p in c.partages_actifs or []}
        moi = [u for u in lies if u in noms]
        vus = echos.visibles(c, moi)
        comptes = echos.comptes_discord(noms) if discord_id else {}
        groupes = echos.mentions_groupes(c, {t: noms[t] for t in moi}, comptes, discord_id)
        liste = []
        for e, vises in vus:
            texte, images = echos.markdown(e.texte, comptes, groupes)
            pour = 'toute la coterie' if e.general else ', '.join(noms[t] for t in sorted(vises, key=lambda t: (t not in moi, noms[t].lower()))) or 'personne'
            liste.append({'id': e.id, 'titre': e.titre, 'texte': texte, 'images': images, 'pings': [k for t in echos.cites(e.texte) for k, _ in comptes.get(t, ())], 'prive': not e.public, 'expiration': e.expiration, 'pour': pour})
        out.append((c.nom, bool(lies), liste))
        if moi and discord_id:
            echos.marque_lus(c, moi, [e.id for e, _ in vus])
    return out
