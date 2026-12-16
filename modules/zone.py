#!/usr/bin/env python3
#coding: utf-8

"""Effets de zone (Explosion, Flash, pièges, potions, parchemins…) : lit toutes les cibles dans le mail du lanceur.
Un événement par cible reste en base ; l'affichage n'en montre qu'un, avec les cibles par catégorie."""

import re

CIBLE = re.compile(r"^[ \t]*(?:-\s*)?(?:(?P<nom>[^\n]{1,90}?)\s+\((?P<id>\d+)\)\s+a|(?P<soi>Vous\s+avez))\s+été\s+(?P<sort>influencé|victime\s+du\s+piège|tué\s+par\s+cet\s+effet)", re.M)
CATEGORIES = (('affecte', 'Affecté'), ('resiste', 'Résisté'), ('amenuise', 'Effet amenuisé'), ('mort', 'Mort'))


def carac(t):
    """« Att : -9 | Esq : -9 » → « ATT -9 ESQ -9 »"""
    t = re.sub(r'Effet\s+immédiat\s*:', '', t)
    t = re.sub(r'\b(Att|Esq|Vue|Deg|Reg|Arm)\b', lambda m: m.group(0).upper(), t)
    t = re.sub(r'(\d)\s+(?=D\d)', r'\1', re.sub(r'\s*:\s*(?=[-+\d])', ' ', t))
    return ' '.join(t.replace('|', ' ').split())


def moitie(effet):
    """Effet amenuisé d'une potion ou d'un parchemin : la moitié, arrondie vers zéro (comparé aux mails des victimes)."""
    parts = [p for p in effet.split('|') if not re.match(r'\s*(Effet de zone|Durée|\d+ cibles)', p)]
    return carac(' | '.join(re.sub(r'([-+])\s*(\d+)', lambda m: '%s%d' % (m.group(1), int(m.group(2)) // 2), p) for p in parts))


def lire_cibles(body, owner_id, owner_nom):
    """Cibles du mail, dans l'ordre : [{id, nom, cat, mort, sr, resi, pv, effet, des, tours, glue}]"""
    body = re.split(r'\n[^\n]*Vous\s+avez\s+configuré\s+votre\s+compte', body or '')[0]
    trouves, cibles, amenuise, fin = list(CIBLE.finditer(body)), [], False, 0
    for i, m in enumerate(trouves):
        amenuise = amenuise or 'amenuise' in body[fin:m.start()]
        fin = m.end()
        id_ = int(m.group('id') or owner_id)
        tue = m.group('sort').startswith('tué')
        if tue and cibles and cibles[-1]['id'] == id_:   # « X a été tué par cet effet » après le détail de X
            cibles[-1]['mort'] = True
            continue
        seg = body[m.end():trouves[i + 1].start() if i + 1 < len(trouves) else len(body)]
        val = lambda r: next((x.group(1) for x in [re.search(r, seg)] if x), None)
        pv = val(r'PV\s*:\s*[-+]?\d+\s*D\d+\s*\(([-+]?\d+)\)') or val(r'PV\s*:\s*([-+]?\d+)(?!\s*D?\d)')
        deg = val(r'(?:subi|infligé)\s+(\d+)\s+points?\s+de\s+dégâts')
        cibles.append({
            'id': id_, 'nom': re.sub(r"^(?:(?:une?|l[ea])\s+|l')", '', m.group('nom').strip()) if m.group('nom') else owner_nom,
            'mort': tue or 'tué par cet effet' in seg, 'resiste': 'EFFET REDUIT' in seg or 'AUCUN EFFET' in seg, 'amenuise': amenuise,
            'sr': val(r'Seuil\s+de\s+Résistance[^:\n]*:\s*(\d+)'), 'resi': val(r'Jet\s+de\s+Résistance\s*:\s*(\d+)'),
            'pv': pv or (deg and '-' + deg), 'des': val(r'(PV\s*:\s*[-+]?\d+\s*D\d+)\s*\('),
            'effet': val(r'hors\s+décumul\)\s*:\s*([^\n]+)'), 'tours': val(r'^[^\n]*pour\s+une\s+durée\s+de\s+(\d+)\s+tour'),
            'glue': val(r'englué[^\n]*?pour\s+(\d+)\s+tour')})
    for c in cibles:
        c['cat'] = next((k for k in ('mort', 'resiste', 'amenuise') if c[k]), 'affecte')
    return cibles


def entete(cibles):
    """Effet et durée à pleine puissance, pour la première ligne"""
    c = next((c for c in cibles if not c['resiste'] and not c['amenuise']), None)
    return (carac(c['effet'] or c['des'] or '') or None, int(c['tours']) if c['tours'] else None) if c else (None, None)


def texte(cibles, effet_mail=None):
    """Une ligne par cible, sous sa catégorie. effet_mail : effet d'une potion ou d'un parchemin, que le mail ne redonne pas par cible."""
    plein, tours = entete(cibles)
    lignes = []
    for cat, titre in CATEGORIES:
        groupe = [c for c in cibles if c['cat'] == cat]
        if not groupe:
            continue
        reduit = ''
        if cat == 'amenuise':
            reduit = moitie(effet_mail) if effet_mail else carac(groupe[0]['effet'] or groupe[0]['des'] or '')
        if len(groupe) > 1 and cat != 'amenuise':
            titre += 's'
        lignes.append('%s (%d)%s :' % (titre, len(groupe), ' ' + reduit if reduit else ''))
        for c in groupe:
            effet = carac(c['effet'] or '')
            detail = ['PV ' + c['pv'] if c['pv'] else '', effet if effet not in (plein or '', reduit) else '',
                      'englué %sT' % c['glue'] if c['glue'] else '',
                      '/%sT' % c['tours'] if c['tours'] and int(c['tours']) != tours else '']
            detail = re.sub(r'^/', 'DURÉE ', ' '.join(d for d in detail if d).replace(' /', '/'))
            jets = ' '.join('%s %s' % (n, v) for n, v in (('RESI', c['resi']), ('SR', c['sr'])) if v is not None)
            lignes.append('- %s (%d)%s%s' % (c['nom'], c['id'], ' : ' + detail if detail else '', ' (%s)' % jets if jets else ''))
    return '\n'.join(lignes)


if __name__ == '__main__':   # python3 modules/zone.py
    b = ("un Incube [Mineur] (8098146) a été influencé par l'effet du sortilège : Explosion.\n  Seuil de Résistance de la cible :  10 %\n  Jet de Résistance :  99\nPV : -7D3 (-16)\n"
         "un Incube [Mineur] (8098146) a été tué par cet effet.\n***\nune Méduse [Vétéran] (8073860) a été influencé par l'effet du sortilège : Explosion.\n  Jet de Résistance :  3\nLe sortilège a donc un EFFET REDUIT.\nPV : -3D3 (-8)\n"
         "***\nL'effet s'amenuise.\n***\nVous avez été influencé par l'effet du sortilège : Explosion.\nPV : -3D3 (-6)\n")
    c = lire_cibles(b, 24, 'Moi')
    assert [(x['id'], x['cat'], x['pv']) for x in c] == [(8098146, 'mort', '-16'), (8073860, 'resiste', '-8'), (24, 'amenuise', '-6')], c
    assert entete(c) == ('PV -7D3', None)
    assert moitie('VUE : -15 | Effet de zone | Durée : 2 tours') == 'VUE -7' and moitie('Effet de zone | Effet immédiat : PV : -8 D3') == 'PV -4D3'
    print(texte(c))
