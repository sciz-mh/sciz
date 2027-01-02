#!/usr/bin/env python3
# coding: utf-8
"""Couleur du bandeau et sens (épées ou bouclier) des notifications Discord. Le texte publié aux joueurs
est dans web/front/src/components/CouleursDialog.vue : les garder d'accord, teintes comprises."""

import re

# 0x010101 : Discord prend 0 pour « pas de couleur »
NOIR, ROUGE, ORANGE, VERT, VIOLET, ROSE, BLEU, JAUNE, MARRON, GRIS = (
    0x010101, 0xe02020, 0xff8c00, 0x2ecc71, 0x9b59b6, 0xff7eb9, 0x3498db, 0xffe100, 0x8b5a2b, 0x95a5a6)
ORDRE = (NOIR, ROUGE, ORANGE, VERT, VIOLET, ROSE, BLEU, JAUNE, MARRON, GRIS)   # la première l'emporte
EPEES, BOUCLIER = 'fight-icon.svg', 'shield.svg'

RATE = re.compile(r'\brat[ée]e?\b|\bannulée?\b|sans résultat')
# Combats : [couleur, début ou morceau du type en minuscules], le premier qui correspond
ATTAQUES = re.compile(r"""^(attaque(r|\ précise|\ parée)?$|clone\ n|contre-attaque|projectile|vampirisme|coup\ de\ butoir|botte\ secr|coup\ perforant|charge$|frénésie|rotobaffe
    |siphon|griffe\ du\ sorcier|rafale\ psychique|explosion$|rune\ explosive|hypnotisme|fracassage|balayage|abordement|percution|sortilège\ d.obsidienne|lancer\ de\ cr
    |saisie|projection|piège|déclenchement)""", re.X)
NOMMES = (
    (GRIS, r'^lancer de boule de neige|^sublifusion'),
    (VERT, r'programmée|^programm|^parade|^retraite|^interposition'),
    (ORANGE, r'\bglue\b|^baroufle|pàïntûré'),
    (ROSE, r'^dressage|^marquage|golemologie|nécromancie'),
    (ROUGE, ATTAQUES),
    (VERT, r'^bénédiction|^protection|^sacrifice'),
    (JAUNE, r'^identification'),
    (MARRON, r'^mélange'),
    (VIOLET, r"^pistage|portail|^roulade|orienter"),
)
SORTS = (   # après les pouvoirs de monstre
    (ORANGE, r'^flash|^vue troublée|^faiblesse|^insulte|^hurlement|^paralysie'),
    (VERT, r"^augmentation|^armure eth|^accélération|^régénération|^vision|^voir le cach|^bulle|^lévitation|^invisibilité|^camouflage|^clonage|^shamaner|^painthure"),
)
ARTISANAT = re.compile(r'^(renif|min|taill|réparation|mélange|concassage|grattage|bidouille|ecriture|écriture)')
EFFET = re.compile(r"effet\s+est\s+le\s+suivant\s*:(.*?)(?:\n\s*-\s|\n\s*\*|L'effet\s|\bIl\s|Cette\s+action|$)", re.S)


def nommee(regles, t):
    return next((c for c, r in regles if re.search(r, t)), None)


def effet(body):
    """Potion ou parchemin, d'après son effet : rouge s'il ôte des PV, vert si les bonus dominent, sinon orange ; None si le mail ne le dit pas"""
    m = EFFET.search(body or '')
    signes = re.findall(r'\b(ATT|ESQ|DEG|REG|VUE|PV|Armure|RM|MM|Concentration|Fatigue|TOUR)\s*:\s*([-+])\s*\d', m.group(1)) if m else []
    if ('PV', '-') in signes:
        return ROUGE
    if not signes:
        return None
    bons = sum((s == '-') if k in ('TOUR', 'Fatigue') else (s == '+') for k, s in signes)
    return VERT if bons > len(signes) - bons else ORANGE


def combat(type_, mort=False, pv=False, monstre=False, consommable=False, body=''):
    t = re.sub(r' +', ' ', re.sub(r'^Utilisation : ', '', type_ or '')).strip().lower()
    t = re.sub(r'^(piège[^(]*) \(.*', r'\1', t)   # « Piège à glue (charge annulée sur …) » : c'est le piège subi qui compte
    if mort:
        return NOIR
    if pv:
        return ROUGE
    if RATE.search(t):
        return GRIS
    if consommable:
        # nommées : rien à compter dans leur effet
        return effet(body) or (ORANGE if re.search('pàïntûré|^flash', t) else GRIS)
    return nommee(NOMMES, t) or (ORANGE if monstre else nommee(SORTS, t) or GRIS)


def _combat(e):
    return combat(e.type, mort=e.icon() in ('skull.svg', 'tombe.svg'), pv=int(e.pv or 0) > 0, monstre=e.att_id is not None and int(e.att_id) > 300000,
                  consommable=bool(re.search(r'Potion|Parchemin', e.mail_subject or '')), body=e.mail_body)


def sens(e, couleur):
    """Épées si un membre agit contre quelqu'un, bouclier si lui ou son suivant est visé"""
    if re.search(r'Attaquant\s*-\s*Suivant', e.mail_subject or ''):
        return EPEES
    if e.att_id is None:   # lanceur inconnu : on regarde la cible (les membres reçoivent leurs propres mails)
        return EPEES if e.def_id is not None and e.def_id != e.owner_id and not re.search('suivant', e.mail_subject or '', re.I) else BOUCLIER
    if e.att_id != e.owner_id:
        return BOUCLIER
    # Potion ou parchemin pris soi-même : personne d'autre dans le mail
    seul = e.def_id in (None, e.owner_id) and not e.cibles and re.search(r'Vous\s+avez\s+été\s+influencé|Il\s+vous\s+reste', e.mail_body or '')
    return BOUCLIER if e.def_id == e.owner_id or (seul and EFFET.search(e.mail_body or '')) else EPEES


def classer(e):
    """(couleur, icône du sens ou None) d'un événement"""
    genre, t = type(e).__name__, (getattr(e, 'type', None) or '').lower()
    if genre == 'battleEvent':
        c = min((_combat(x) for x in (e.freres or [e])), key=ORDRE.index)
        return c, sens(e, c) if c in (NOIR, ROUGE, ORANGE) else None
    if genre == 'tresorEvent':
        if t.startswith('perte'): return NOIR, None
        if 'explosé' in t: return ROUGE, BOUCLIER
        if RATE.search(t) or t.startswith('lancer'): return GRIS, None
        return VERT if t.startswith('shamaner') else MARRON if ARTISANAT.search(t) else JAUNE, None
    if genre == 'cpEvent': return ROUGE, EPEES
    if genre == 'userEvent':
        artisanat = t.startswith(('écriture', 'apprentissage de sonorité', 'apprentissage de maquillage')) and not RATE.search(t)
        return NOIR if t == 'activation mortelle' else MARRON if artisanat else GRIS, None
    if genre == 'champiEvent' and t.startswith('jardinage'): return GRIS if RATE.search(t) else MARRON, None
    if genre == 'followerEvent' and RATE.search(t): return GRIS, None
    return {'cdmEvent': BLEU, 'aaEvent': BLEU, 'champiEvent': JAUNE, 'followerEvent': ROSE, 'moveEvent': VIOLET, 'tpEvent': VIOLET}.get(genre, GRIS), None


if __name__ == '__main__':   # python3 -m modules.couleurs
    potion = "Son effet est le suivant : %s\n - Vous avez été influencé.\n"
    for attendu, args in (
            (NOIR, dict(type_='Explosion', mort=True, pv=True)), (ROUGE, dict(type_='Attaque  ')), (ROUGE, dict(type_='Contre-attaquer')), (ROUGE, dict(type_='Griffe du sorcier : venin insidieux')),
            (ROUGE, dict(type_='Fracassage')), (ORANGE, dict(type_='Attaque paralysante', monstre=True)), (ROUGE, dict(type_='Attaque paralysante', monstre=True, pv=True)),
            (ORANGE, dict(type_='Glue')), (ORANGE, dict(type_='Piège à glue')), (ORANGE, dict(type_='Piège à glue (charge annulée sur Mohrg)')), (ROUGE, dict(type_='Piège à feu (charge annulée sur Mohrg)')), (ROUGE, dict(type_='Piège à feu')), (ORANGE, dict(type_='Baroufle')), (ORANGE, dict(type_='Vol de mouches', monstre=True)),
            (VERT, dict(type_='Contre-attaque programmée')), (GRIS, dict(type_='Programmation ratée')), (GRIS, dict(type_='Charge annulée')), (VERT, dict(type_='Bulle anti-magie')), (VERT, dict(type_='Augmentation de l´attaque')),
            (VIOLET, dict(type_='Roulade')), (ROUGE, dict(type_='Roulade', pv=True)), (VIOLET, dict(type_='Pistage')), (ROSE, dict(type_='Marquage')), (VERT, dict(type_='Bénédiction du Furgolin', monstre=True)),
            (GRIS, dict(type_='Lancer de boule de neige')), (GRIS, dict(type_='Lancer de potions raté', consommable=True, body=potion % 'PV : -2 D3')),
            (ROUGE, dict(type_='Toxine violente', consommable=True, body=potion % '\nEffet immédiat : PV : -2 D3')),
            (ORANGE, dict(type_='Métomol', consommable=True, body=potion % 'TOUR : -30 min | Armure : -4 | Durée : 4 tours')),
            (VERT, dict(type_='Utilisation : Plan génial', consommable=True, body=potion % 'ATT : +1 D6 | DEG : +2 | TOUR : -30 min | Durée : 2 tours')),
            (ORANGE, dict(type_="Yeu'ki'pic", consommable=True, body=potion % 'VUE : -5 | Effet de zone | Durée : 2 tours')),
            (ORANGE, dict(type_='Potion de pàïntûré', consommable=True, body=potion % 'Pàïntûré | Durée : 3 tours')), (GRIS, dict(type_='Inconnu'))):
        assert combat(**args) == attendu, (args, hex(combat(**args)))
    print('OK')
