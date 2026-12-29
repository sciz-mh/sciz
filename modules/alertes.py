#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alertes de SCIZ : messages ajoutés sous la notification d'un combat, d'une CdM, d'une AA ou d'une DLA, selon les réglages de la coterie (Coterie.messages)."""

import math
import os.path, re, traceback

# Réglage de chaque alerte : None (oui ou non), ou (seuil minimum, seuil maximum, seuil de départ). Absente : active ; False : coupée.
ALERTES = {'frappe_troll': None, 'frappe_mythique': None, 'attaque_suivant': None,
           'malus_pv': (1, 999, 50), 'malus_pct': (1, 99, 25),   # deux seuils de la même alerte (malus_pv) : PV, ou % des PV max
           'pv_bas': (1, 99, 30), 'blessure': (1, 99, 70)}
PERTE = re.compile(r'\bPV\s*:\s*-\s*(\d+)(?!\d|\s*D\d)')   # « PV : -22 », pas « PV : -2D3 »


def reglage_valide(cle, v):
    if v is False:
        return True
    if ALERTES[cle] is None:
        return v is True
    return isinstance(v, int) and not isinstance(v, bool) and ALERTES[cle][0] <= v <= ALERTES[cle][1]


def actives(messages):
    """{clé: True ou seuil} des alertes actives, d'après Coterie.messages"""
    m = messages or {}
    seuils = m.get('seuils') or {}
    return {k: m.get(k, seuils.get(k, b[2]) if b else True) for k, b in ALERTES.items() if m.get(k) is not False}


def perte(e):
    """PV perdus tout de suite par la cible, None si le mail ne le dit pas (ou en dés)"""
    if e.pv is not None:
        return int(e.pv)
    cible = next((c for c in e.cibles or [] if c['id'] == e.def_id), None)
    if cible is not None and re.fullmatch(r'-\d+', str(cible['pv'] or '')):
        return -int(cible['pv'])
    m = PERTE.search(e.capa_effet or '') if not e.capa_tour else None
    return int(m.group(1)) if m else None


def grosse_perte(perdu, reglages, maxi):
    pct = reglages.get('malus_pct')
    return perdu > reglages['malus_pv'] or bool(maxi and pct and perdu * 100 > pct * maxi)


def en_pct(perdu, maxi):
    return ' (%d %% de ses PV)' % round(perdu * 100 / maxi) if maxi else ''


def reste(lo, hi):
    if lo is None:
        return ''
    return ', risque de mort' if lo <= 0 else ', il lui en restera %s avec sa régénération' % (lo if lo == hi else '%d à %d' % (lo, hi))


def est_frappe(e):
    """Attaque, même esquivée, ou pouvoir qui blesse tout de suite. Une aura répond à une attaque : ce n'en est pas une."""
    if (e.type or '').lower().startswith('aura') or e.soin:
        return False
    return e.att is not None or e.pv is not None or (not e.capa_tour and re.search(r'\bPV\s*:\s*-', e.capa_effet or '') is not None)


def combat(e, reglages, membres, est_mob, pv_max, prochaine_perte, bilan, annonce):
    """[(clé, texte)] des alertes d'un combat (battleEvent). membres : numéros de la coterie. Appelés seulement si besoin :
    pv_max(trõll), prochaine_perte(trõll) -> (PV perdus à la prochaine activation, PV qu'il lui restera avec sa régénération : min, max, ou None) ou None,
    bilan(cible) -> (PV min, PV max, PV max min, PV max max) estimés après ce coup, ou None,
    annonce(clé, être, au-delà du seuil) -> True s'il faut prévenir (voir passage)."""
    res = []
    actif = lambda cle: reglages.get(cle) not in (None, False)
    frappe, perdu = est_frappe(e), perte(e)
    par = ' par ' + e.att_being.nom_complet if e.att_being is not None else ''
    pv = ' : PV -%d' % perdu if perdu else ''
    if e.def_id == e.owner_id and e.def_id in membres and e.att_id != e.owner_id:   # le mail d'un membre visé
        qui = e.def_being.nom_complet
        gros = actif('malus_pv') and perdu and grosse_perte(perdu, reglages, pv_max(e.def_id))
        pv = '' if gros else pv   # dits une seule fois
        if frappe and e.att_id is not None:
            if not est_mob(e.att_id):
                if actif('frappe_troll') and e.att_id not in membres:
                    res.append(('frappe_troll', '%s frappé par un trõll hors coterie, %s%s' % (qui, e.att_being.nom_complet, pv)))
            elif actif('frappe_mythique') and getattr(e.att_being, 'age', None) == 'Mythique':
                res.append(('frappe_mythique', '%s frappé par un mythique, %s%s' % (qui, e.att_being.nom_complet, pv)))
        if gros:
            res.append(('malus_pv', '%s perd %d PV d\'un coup%s%s' % (qui, perdu, en_pct(perdu, pv_max(e.def_id)), '' if res else par.replace(' par ', ', ', 1))))
        if actif('malus_pv') and e.capa_tour and re.search(r'\bPV\s*:\s*-', e.capa_effet or ''):
            p = prochaine_perte(e.def_id)
            if p is None:   # profil non partagé : ce que dit ce mail
                m = PERTE.search(e.capa_effet)
                p = (int(m.group(1)), None, None) if m else None
            if p is not None and grosse_perte(p[0], reglages, pv_max(e.def_id)):
                res.append(('malus_pv', '%s perdra %d PV à sa prochaine activation%s%s' % (qui, p[0], en_pct(p[0], pv_max(e.def_id)), reste(*p[1:]))))
        if actif('pv_bas') and e.vie is not None:
            m, vie, x = pv_max(e.def_id), int(e.vie), reglages['pv_bas']
            if m and annonce('pv_bas', e.def_id, 0 < vie * 100 < x * m):
                res.append(('pv_bas', '%s sous %d %% de ses PV : %s%d/%d' % (qui, x, '~' if e.vie_estimee else '', vie, m)))
    elif e.suivant_id is not None and e.suivant_id == e.def_id:
        if actif('attaque_suivant') and e.att_id not in membres and (frappe or re.search(r'Défenseur\s*-\s*Suivant', e.mail_subject or '')):
            res.append(('attaque_suivant', '%s attaqué%s%s' % (e.nomme(e.def_being), par, pv)))
    if actif('blessure') and e.att_id == e.owner_id and perdu and e.def_id is not None and e.def_id not in membres and e.def_id != e.suivant_id:
        b = None if e.mort else bilan(e.def_id)
        if e.mort:
            annonce('blessure', e.def_id, False)
        elif b is not None:
            pct = 100 - 50 * (b[0] + b[1]) / ((b[2] + b[3]) / 2)
            if annonce('blessure', e.def_id, b[1] > 0 and pct >= reglages['blessure']):
                res.append(('blessure', texte_blessure(e.def_being, pct, b)))
    return res


def groupe(alertes_):
    """Les alertes d'un même événement en une ligne : (clés, texte). Le nom de la cible, commun, n'est dit qu'une fois."""
    if not alertes_:
        return [], None
    textes = [t for _, t in alertes_]
    commun = os.path.commonprefix(textes)
    n = commun.rfind(')') + 1 if len(textes) > 1 else 0
    return [c for c, _ in alertes_], textes[0] + ''.join(' | ' + t[n:].strip() for t in textes[1:])


def texte_blessure(cible, pct, b):
    return '%s blessé à environ %d %%' % (cible.nom_complet, min(99, round(pct))) + ('' if b is None else ' : il reste %s PV' % (b[0] if b[0] == b[1] else '%d à %d' % b[:2]))


def constat(e, cible, reglages, membres, bilan, annonce):
    """Alerte d'une CdM ou d'une AA : la blessure lue sur la cible"""
    x = reglages.get('blessure')
    if not x or cible is None or cible.id in membres or e.blessure is None or not annonce('blessure', cible.id, e.blessure >= x and not getattr(cible, 'mort', False)):
        return []
    return [('blessure', texte_blessure(cible, e.blessure, bilan(cible.id)))]


def activation(e, reglages, membres, annonce):
    """Alerte d'un mail d'activation de DLA (userEvent)"""
    x = reglages.get('pv_bas')
    if not x or e.owner_id not in membres or e.type != 'DLA activée' or not e.pdv or not e.pv_max or not annonce('pv_bas', e.owner_id, e.pdv * 100 < x * e.pv_max):
        return []
    return [('pv_bas', '%s (%d) sous %d %% de ses PV : %d/%d' % (e.owner_nom, e.owner_id, x, e.pdv, e.pv_max))]


# (salon, trõll) -> (dernière activation, PV annoncés) : plusieurs venins d'affilée ne répètent pas la même alerte
# shortcut: en mémoire, un redémarrage peut répéter une alerte ; à mettre en base si ça gêne
MALUS_DITS = {}
# (salon, clé, être) -> événement qui a déclenché l'alerte, tant que l'être reste au-delà du seuil
# shortcut: en mémoire aussi, même limite
AU_DELA = {}


def passage(cle, au_dela, event_id):
    """Vrai au passage du seuil seulement ; l'alerte se réarme quand l'être repasse de l'autre côté."""
    if not au_dela:
        AU_DELA.pop(cle, None)
        return False
    return AU_DELA.setdefault(cle, event_id) == event_id   # même événement relu (envoi raté) : à redire


def dites(event, hook, reglages, membres):
    """(clés, texte) de l'alerte de cet événement pour la coterie de ce hook, ([], None) sans alerte. Une alerte en échec ne bloque jamais la notification."""
    if not reglages:
        return [], None
    import modules.globals as sg
    try:
        return groupe(_dites(event, hook, reglages, membres))
    except Exception:
        sg.db.session.rollback()
        (sg.logger.error if sg.logger else print)('exception sur les alertes de l\'événement %s\n%s' % (event.id, traceback.format_exc()))
        return [], None


def _dites(event, hook, reglages, membres):
    # Chargées ici : classes.coterie utilise ce module
    from classes.being import Being
    from classes.being_troll_private import TrollPrivate
    from classes.event_aa import aaEvent
    from classes.event_battle import battleEvent
    from classes.event_cdm import cdmEvent
    from classes.event_user import userEvent
    from modules import recap, troll_lookup
    import modules.globals as sg

    def pv_max(tid):
        t = sg.db.session.get(TrollPrivate, (tid, tid))
        return t.pdv_max if t is not None else None

    def prochaine_perte(tid):
        r = next((r for r in troll_lookup.coterie_status(hook.coterie)[0] if r['id'] == tid), None)
        if r is None:
            return None
        reg, pv = troll_lookup.reg_pv_tours(r, 1)[0][:2]
        lo, hi = troll_lookup.pv_reactivation(r['pdv'], r['pdv_max'], r['reg_de'], reg, pv)
        cle, activation_, perdra = (hook.id, hook.coterie.id, tid), r.get('activation'), max(0, -pv)
        if grosse_perte(perdra, reglages, r['pdv_max']):
            avant = MALUS_DITS.get(cle)
            if avant is not None and avant[0] == activation_ and avant[1] >= perdra:
                return 0, None, None
            MALUS_DITS[cle] = (activation_, perdra)
        return perdra, lo, hi

    def bilan(being_id):
        r = recap.bilan_pv(hook, being_id, event)
        if r is None or r['mort'] or not r['pv_max'] or not r['pv_max'][1] or r['etat']['mort'] or r['etat']['lo'] is None:
            return None
        if r['pv_max'][1] == math.inf:   # « PV supérieurs à 200 » : pas de pourcentage possible
            return None
        return (r['etat']['lo'], r['etat']['hi']) + tuple(r['pv_max'])

    def annonce(cle, being_id, au_dela):
        return passage((hook.id, hook.coterie.id, cle, being_id), au_dela, event.id)

    if isinstance(event, battleEvent):
        return combat(event, reglages, membres, Being.is_mob, pv_max, prochaine_perte, bilan, annonce)
    if isinstance(event, (cdmEvent, aaEvent)):
        return constat(event, event.mob if isinstance(event, cdmEvent) else event.troll, reglages, membres, bilan, annonce)
    return activation(event, reglages, membres, annonce) if isinstance(event, userEvent) else []


if __name__ == '__main__':   # python3 -m modules.alertes
    from types import SimpleNamespace as N
    etre = lambda i, nom, age=None: N(id=i, nom_complet='%s%s (%d)' % (nom, ' [%s]' % age if age else '', i), age=age)
    A, B, X = etre(1, 'Ana'), etre(2, 'Bob'), etre(9, 'Xor')
    M, G = etre(5000001, 'Effrit', 'Mythique'), etre(5000002, 'Gowap', 'Ancêtre')
    def ev(a, dfd, owner, **k):
        d = dict(att=None, pv=None, vie=None, soin=None, capa_effet=None, capa_tour=None, type='Attaque', cibles=[], suivant_id=None, mail_subject='', vie_estimee=False, mort=False)
        d.update(k)
        return N(att_being=a, att_id=a and a.id, def_being=dfd, def_id=dfd.id, owner_id=owner.id, nomme=lambda b: b.nom_complet + ' (suivant de Ana)', **d)
    tout = {'frappe_troll': True, 'frappe_mythique': True, 'attaque_suivant': True, 'malus_pv': 30, 'malus_pct': 25, 'pv_bas': 40, 'blessure': 70}
    def go(e, r=tout, perte_=(58, -2, 4), bil=(20, 40, 100, 100), an=lambda c, b, au_dela: au_dela):
        return [t for _, t in combat(e, r, {1, 2}, lambda i: i > 1000000, lambda i: 100, lambda i: perte_, lambda i: bil, an)]
    assert go(ev(X, A, A, att=50, pv=10, vie=90)) == ['Ana (1) frappé par un trõll hors coterie, Xor (9) : PV -10']
    assert go(ev(X, A, A, att=50)) == ['Ana (1) frappé par un trõll hors coterie, Xor (9)']                   # esquivé
    assert go(ev(X, A, A, type='Explosion', capa_effet='PV : -22', vie=70)) == ['Ana (1) frappé par un trõll hors coterie, Xor (9) : PV -22']
    assert go(ev(B, A, A, att=50, pv=10, vie=90)) == [] and go(ev(X, A, A, type='Vue troublée', capa_effet='Vue : -3', capa_tour=2)) == []
    assert go(ev(M, A, A, att=50, pv=10, vie=90)) == ['Ana (1) frappé par un mythique, Effrit [Mythique] (5000001) : PV -10']
    assert go(ev(M, A, A, type='Aura de feu', capa_effet='PV : -2D3')) == [] and go(ev(G, A, A, att=5, pv=1, vie=90)) == []
    assert go(ev(None, A, A, type='Piège à feu', pv=20, vie=35, vie_estimee=True)) == ['Ana (1) sous 40 % de ses PV : ~35/100']
    assert go(ev(G, A, A, att=5, pv=5, vie=40)) == []          # pile au seuil
    # Une alerte au passage, réarmée quand on repasse de l'autre côté
    n = iter(range(99))
    an = lambda c, b, au_dela: passage((0, c, b), au_dela, next(n))
    assert [len(go(ev(G, A, A, att=5, pv=5, vie=w), an=an)) for w in (30, 20, 60, 35, 34)] == [1, 0, 0, 1, 0]
    assert [len(go(ev(A, M, A, att=5, pv=5), bil=b + (100, 100), an=an)) for b in ((40, 50), (20, 30), (5, 9), (50, 60), (20, 30))] == [0, 1, 0, 0, 1]
    lu = lambda c, b: [t for _, t in constat(N(blessure=b), c, tout, {1, 2}, lambda i: (20, 40, 100, 100), an)]
    assert lu(M, 90) == [] and lu(M, 50) == [] and lu(M, 90) == ['Effrit [Mythique] (5000001) blessé à environ 90 % : il reste 20 à 40 PV'] and lu(M, 95) == []
    assert len(lu(X, 80)) == 1 and lu(X, 80) == [] and lu(A, 90) == [] and lu(X, None) == []
    assert passage('k', True, 7) and passage('k', True, 7) and not passage('k', True, 8)
    assert go(ev(G, A, A, att=5, pv=31, vie=60)) == ["Ana (1) perd 31 PV d'un coup (31 % de ses PV), Gowap [Ancêtre] (5000002)"] and go(ev(G, A, A, att=5, pv=25, vie=60)) == [] and len(go(ev(G, A, A, att=5, pv=26, vie=60))) == 1
    assert grosse_perte(51, {'malus_pv': 50}, None) and not grosse_perte(50, {'malus_pv': 50, 'malus_pct': 25}, 200) and not grosse_perte(40, {'malus_pv': 50, 'malus_pct': 25}, None)
    un = lambda e: groupe([(c, t) for c, t in combat(e, tout, {1, 2}, lambda i: i > 1000000, lambda i: 100, lambda i: None, lambda i: None, lambda c, b, a: a)])
    assert un(ev(X, A, A, att=50, pv=60, vie=10)) == (['frappe_troll', 'malus_pv', 'pv_bas'],
        "Ana (1) frappé par un trõll hors coterie, Xor (9) | perd 60 PV d'un coup (60 % de ses PV) | sous 40 % de ses PV : 10/100"), un(ev(X, A, A, att=50, pv=60, vie=10))
    assert un(ev(G, A, A, att=5, pv=60, vie=10))[1] == "Ana (1) perd 60 PV d'un coup (60 % de ses PV), Gowap [Ancêtre] (5000002) | sous 40 % de ses PV : 10/100"
    assert un(ev(B, A, A, att=5, pv=1, vie=90)) == ([], None)
    v = ev(G, A, A, type='Venin', capa_effet='PV : -12', capa_tour=1)
    assert go(v) == ['Ana (1) perdra 58 PV à sa prochaine activation (58 % de ses PV), risque de mort'] and go(v, perte_=(25, 40, 42)) == [] and go(v, perte_=None) == []
    assert go(v, perte_=(58, 55, 57)) == ['Ana (1) perdra 58 PV à sa prochaine activation (58 % de ses PV), il lui en restera 55 à 57 avec sa régénération']
    assert go(ev(X, G, A, att=5, pv=7, suivant_id=G.id)) == ['Gowap [Ancêtre] (5000002) (suivant de Ana) attaqué par Xor (9) : PV -7']
    assert go(ev(A, M, A, att=5, pv=5)) == ['Effrit [Mythique] (5000001) blessé à environ 70 % : il reste 20 à 40 PV']
    assert go(ev(A, M, A, att=5, pv=5), bil=(40, 50, 100, 100)) == [] and go(ev(A, M, A, att=5, pv=5, mort=True)) == [] and go(ev(A, M, A, att=5, pv=5), bil=None) == []
    assert go(ev(X, A, A, att=50, pv=60, vie=10), {}) == []
    cles = lambda e: [c for c, _ in combat(e, tout, {1, 2}, lambda i: i > 1000000, lambda i: 100, lambda i: (58, -2, 4), lambda i: (20, 40, 100, 100), lambda c, b, au_dela: au_dela)]
    assert cles(ev(X, A, A, att=50, pv=60, vie=10)) == ['frappe_troll', 'malus_pv', 'pv_bas'] and cles(ev(M, A, A, att=5)) == ['frappe_mythique'] and cles(v) == ['malus_pv']
    assert cles(ev(X, G, A, att=5, suivant_id=G.id)) == ['attaque_suivant'] and cles(ev(A, M, A, att=5, pv=5)) == ['blessure']
    u = N(owner_id=1, owner_nom='Ana', type='DLA activée', pdv=30, pv_max=100)
    assert activation(u, tout, {1}, lambda c, b, a: a) == [('pv_bas', 'Ana (1) sous 40 % de ses PV : 30/100')] and activation(u, {'pv_bas': 30}, {1}, lambda c, b, a: a) == [] and activation(u, {}, {1}, None) == []
    assert reglage_valide('pv_bas', 30) and reglage_valide('pv_bas', False) and not reglage_valide('pv_bas', True) and not reglage_valide('pv_bas', 100)
    assert actives(None) == {'frappe_troll': True, 'frappe_mythique': True, 'attaque_suivant': True, 'malus_pv': 50, 'malus_pct': 25, 'pv_bas': 30, 'blessure': 70}
    assert actives({'calendrier': False, 'frappe_troll': False, 'pv_bas': 45, 'blessure': False, 'seuils': {'malus_pv': 50}, 'avec_everyone': []}) == {'frappe_mythique': True, 'attaque_suivant': True, 'malus_pv': 50, 'malus_pct': 25, 'pv_bas': 45}
    assert reglage_valide('frappe_troll', True) and not reglage_valide('frappe_troll', 1.5)
    print('OK')
