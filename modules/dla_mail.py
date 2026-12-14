#!/usr/bin/env python3
#coding: utf-8
#
# Lecture du mail d'activation de DLA de MountyHall : source principale de l'état d'un trõll
# (PA, PV et total, bonus/malus de l'ensemble, durée du tour, états, fatigue, concentration,
# BM en cours et BM non encore actifs).

import re

import modules.globals as sg

CONF_SECTION = 'userEventDla'  # expressions de confs/sciz_regex.yaml
_compiled = {}


def _re(key):
    """Expression de la section userEventDla de sciz_regex.yaml, compilée une fois."""
    if key not in _compiled:
        _compiled[key] = re.compile(sg.regex[CONF_SECTION][key])
    return _compiled[key]


# Bonus de l'ensemble -> colonnes du profil (bonus_X_phy / bonus_X_mag)
BONUS_COLS = {'ATT': 'att', 'ESQ': 'esq', 'DEG': 'deg', 'REG': 'reg', 'VUE': 'vue', 'ARMURE': 'arm', 'PVMAX': 'pdv'}
# États affichés par MountyHall -> colonnes du profil
ETATS_COLS = {'camouflé': 'camouflage', 'invisible': 'invisible', 'en mode course': 'course', 'lévite': 'levite',
              'en lévitation': 'levite', 'à terre': 'terre', 'a terre': 'terre', 'immobilisé': 'immobile',
              'englué': 'immobile'}


def minutes(texte):
    """Durée française -> minutes (arrondi à la minute)."""
    m = _re('duree').search(texte or '')
    if not m or not any(m.group(g) for g in ('h', 'm', 's')):
        return None
    return int(m.group('h') or 0) * 60 + int(m.group('m') or 0) + round(int(m.group('s') or 0) / 60)


def _bms(body):
    """{'en_cours': [...], 'a_venir': [...]} : chaque BM = {'nom', 'effets', 'tours'}."""
    res = {'en_cours': [], 'a_venir': []}
    sections = list(_re('bm_section').finditer(body))
    for i, sec in enumerate(sections):
        kind = sec.group('s').lower()
        if kind.startswith('terminés'):
            continue
        key = 'en_cours' if kind.startswith('en cours') else 'a_venir'
        end = body.find('\n\n', sec.end())
        block = body[sec.end():end if end >= 0 else len(body)]
        for line in block.splitlines():
            m = _re('bm_ligne').match(line)
            if m:
                bm = {'nom': m.group('nom').strip(), 'effets': m.group('effets').strip(),
                      'tours': int(m.group('tours')) if m.group('tours') is not None else None}
                if m.group('duree'):  # durée non chiffrée (« Maladie »…)
                    bm['duree'] = m.group('duree').strip()
                res[key].append(bm)
    return res


def parse(body):
    """Ce que dit le mail d'activation de DLA. Seules les informations présentes sont renvoyées."""
    if not body:
        return {}
    r = {}
    m = _re('tour_normal').search(body)
    if m:
        r['tour_base'] = minutes(m.group('d'))
    m = _re('tour_actuel').search(body)
    if m:
        r['tour'] = minutes(m.group('d'))
    for m in _re('tour_ligne').finditer(body):
        d = minutes(m.group('d'))
        if d is None:
            continue
        d = d if m.group('sens') == 'augmentée' else -d
        cause = m.group('cause').lower()
        key = 'tour_poids' if 'poids' in cause else 'tour_blessures' if 'blessure' in cause else \
              'tour_reserve' if 'réserve' in cause else 'tour_bm'
        r[key] = r.get(key, 0) + d
    m = _re('etats').search(body)
    r['etats'] = [e.group('etat') for e in _re('etat').finditer(m.group('etats'))] if m else []
    m = _re('pa').search(body)
    if m:
        r['pa'], r['pa_max'] = int(m.group('pa')), int(m.group('pa_max'))
        # sans mention de concentration dans cette ligne, elle est nulle
        r['concentration'] = int(m.group('conc') or 0)
        r['concentration_bonus'] = int(m.group('conc_bonus') or 0)
    m = _re('pdv_full').search(body)
    if m:
        r['pdv'] = r['pv_max'] = int(m.group('pdv'))
    else:
        m = _re('pdv').search(body)
        if m:
            r['pdv'], r['pv_max'] = int(m.group('pdv')), int(m.group('pv_max'))
    m = _re('fatigue').search(body)
    if m:
        r['fatigue'] = int(m.group('f')) + int(m.group('fb') or 0)
    m = _re('bm_total').search(body)
    if m:
        bonus = {}
        for item in m.group('l').split('|'):
            im = _re('bm_item').match(item)
            if not im:
                continue
            label = im.group('l').strip().upper()
            vm = _re('bm_valeur').match(im.group('v').replace(' ', ''))
            if not vm:
                continue
            bonus[label] = (int(vm.group('a')), int(vm.group('b')) if vm.group('b') is not None else None, vm.group('u'))
        r['bonus'] = bonus
    r['bms'] = _bms(body)
    return r


def apply(troll_private, data):
    """Reporte sur le profil (ligne propre du trõll) ce que dit le mail d'activation de DLA.
    PA, PV, position et DLA sont déjà repris par userEvent ; ici le reste de l'état."""
    if 'bonus' in data:
        b = data['bonus']
        for label, col in BONUS_COLS.items():
            phy, mag, _ = b.get(label, (0, None, None))
            # « REG : +3 » : une seule valeur ; « ATT : +0\+5 » : physique \ magique
            setattr(troll_private, 'bonus_' + col + '_phy', phy)
            setattr(troll_private, 'bonus_' + col + '_mag', mag or 0)
        if 'TOUR' in b:
            # bonus/malus du tour (équipement, mouches, effets) ; la réserve de PV, que le profil n'a pas,
            # est rangée en « magique » pour que la durée calculée du tour reste celle du mail
            troll_private.bonus_tour_phy, troll_private.bonus_tour_mag = b['TOUR'][0], data.get('tour_reserve', 0)
    if data.get('pv_max') is not None and 'bonus' in data:
        base = data['pv_max'] - (troll_private.bonus_pdv_phy or 0) - (troll_private.bonus_pdv_mag or 0)
        troll_private.base_pdv_min = troll_private.base_pdv_max = base
    if data.get('tour_base') is not None:
        troll_private.base_tour_min = troll_private.base_tour_max = data['tour_base']
    if 'tour_poids' in data or 'tour_base' in data:
        troll_private.malus_poids_phy, troll_private.malus_poids_mag = data.get('tour_poids', 0), 0
    if 'fatigue' in data:
        troll_private.fatigue = data['fatigue']
    if 'concentration' in data:
        troll_private.base_concentration = data['concentration']
        troll_private.bonus_concentration_phy, troll_private.bonus_concentration_mag = data['concentration_bonus'], 0
    etats = [e.strip().lower() for e in data.get('etats', [])]
    for col in set(ETATS_COLS.values()):
        setattr(troll_private, col, any(ETATS_COLS.get(e) == col for e in etats))
