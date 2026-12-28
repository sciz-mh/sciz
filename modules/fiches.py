#!/usr/bin/env python3
#coding: utf-8
#
# Fiches de /sciz troll et /sciz mob, communes au bot Discord et à l'extension du jeu (qui les lit en JSON)

from classes.being import Being
from modules import carte, mob_lookup, troll_lookup
import datetime, re
import discord
import modules.globals as sg

def mob(coterie, mob_id):
    """Fiche du monstre prête pour mob_embed, ou None si la coterie ne le connaît pas"""
    f = mob_lookup.mob_fiche(coterie, mob_id)
    if f:
        if f['pos']:
            t = sg.db.session.get(Being, f['pos'][4])
            f['vu_par'] = '%s (%d)' % (t.nom, t.id) if t is not None else None
        f['blason'] = f['mob'].blason_uri
        f['titre'], f['lien'] = f['mob'].nom_complet, f['mob'].link
    return f

def extension(coterie, id_):
    """La fiche d'un trõll ou d'un monstre telle que Discord la montre (dict), ou None"""
    if Being.is_mob(id_):
        f = mob(coterie, id_)
        return mob_embed(f).to_dict() if f else None
    texte, troll, capas, sources = troll_lookup.troll_fiche(coterie, id_)
    return troll_embed(texte, None, None, capas, sources, troll_lookup.statut_troll(coterie, id_)).to_dict() if texte else None

def bestiaire(nom, age):
    """La fiche de /sciz bestiaire (dict), ou None sans CdM ; gardée une heure : une espèce courante prend plusieurs secondes"""
    texte = carte._garde(('bestiaire', nom, age), 3600, lambda: sg.req.bestiaire(nom, age))
    return None if 'Basé sur 0 CDM' in texte else bestiaire_embed(texte).to_dict()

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

def troll_embed(text, blason, link, capas, sources, statut=None):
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
    for label, value in head:
        if label in ('Fatigue', 'Concentration') and statut:
            continue   # déjà dans le statut
        embed.add_field(name=label, value=value[:1024], inline=True)
    for label, value in statut or []:
        embed.add_field(name=label, value=value[:1024], inline=label in ('État', 'Fatigue'))
    for label, value in caracs:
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
    if f['proprietaire']:
        embed.add_field(name='Propriétaire', value=discord.utils.escape_markdown(f['proprietaire']), inline=True)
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
