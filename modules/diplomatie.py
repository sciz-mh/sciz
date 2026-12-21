#!/usr/bin/env python3
#coding: utf-8
#
# Diplomatie d'une coterie : qui elle surveille, et avec quel statut

# IMPORTS
from classes.being import Being
from classes.being_troll import Troll
from classes.coterie import Coterie
from classes.coterie_diplomatie import Diplomatie
from classes.guilde import Guilde
from modules import mob_lookup
from modules.sql_helper import unaccent
from sqlalchemy import func
import re
import modules.globals as sg

MAX = 500   # lignes par coterie
STATUTS_MAX = 12
DEFAUT = [{'cle': 'ennemi', 'label': 'Ennemi', 'couleur': '#e00022', 'type': 'ennemi'},
          {'cle': 'surveille', 'label': 'À surveiller', 'couleur': '#f08c00', 'type': 'ennemi'},
          {'cle': 'ami', 'label': 'Ami', 'couleur': '#1f9d55', 'type': 'ami'}]
TYPES = ('ennemi', 'ami')


def _type(s):
    """Type d'une catégorie : le sien, sinon celui de la catégorie par défaut de même clé, sinon ennemi"""
    t = s.get('type')
    return t if t in TYPES else next((d['type'] for d in DEFAUT if d['cle'] == s.get('cle')), 'ennemi')


def statuts(coterie_id):
    """Catégories de la coterie, de la plus à la moins urgente : [{'cle', 'label', 'couleur', 'type'}]"""
    c = sg.db.session.get(Coterie, coterie_id)
    return [dict(s, type=_type(s)) for s in (c.diplo_statuts if c is not None and c.diplo_statuts else None) or DEFAUT]


def ennemis(coterie_id, limite=200):
    """Trõlls des catégories ennemies de la coterie : ceux nommés, puis les membres connus des guildes nommées.
    [{'id', 'nom', 'statut'}], dans l'ordre des catégories."""
    cles = [s['cle'] for s in statuts(coterie_id) if s['type'] == 'ennemi']
    rang = {c: i for i, c in enumerate(cles)}
    rows = sg.db.session.query(Diplomatie.genre, Diplomatie.cible, Diplomatie.statut).filter(
        Diplomatie.coterie_id == coterie_id, Diplomatie.statut.in_(cles), Diplomatie.genre.in_(('troll', 'guilde'))).all() if cles else []
    out, vus = [], set()
    for genre, cible, statut in sorted(rows, key=lambda r: (rang[r[2]], r[0] != 'troll')):
        q = sg.db.session.query(Troll.id, Troll.nom)
        q = q.filter(Troll.id == int(cible)) if genre == 'troll' else q.filter(Troll.guilde_id == int(cible), Troll.nom.isnot(None))
        for i, n in q.limit(limite).all():
            if i not in vus and len(out) < limite:
                vus.add(i)
                out.append({'id': i, 'nom': n or str(i), 'statut': statut})
    return out


def verifie_statuts(data, anciens, utilises):
    """Nouvelle liste de catégories, nettoyée. Les catégories par défaut restent (renommables, recolorables) ; une catégorie
    ajoutée ne se retire que si aucune ligne ne l'utilise ; une nouvelle (sans clé) reçoit une clé libre."""
    if not isinstance(data, list) or not data or len(data) > STATUTS_MAX:
        raise ValueError('Entre 1 et %d catégories.' % STATUTS_MAX)
    connues = {s['cle'] for s in anciens}
    out, prises = [], set()
    for s in data:
        s = s if isinstance(s, dict) else {}
        cle, label, couleur, type_ = (str(s.get(k) or '').strip() for k in ('cle', 'label', 'couleur', 'type'))
        if not 1 <= len(label) <= 30:
            raise ValueError('Chaque catégorie a un nom de 30 caractères au plus.')
        if not re.fullmatch(r'#[0-9a-fA-F]{6}', couleur):
            raise ValueError('Couleur invalide pour « %s ».' % label)
        if cle and (cle not in connues or cle in prises):
            raise ValueError('Demande invalide.')
        if not cle:
            cle = next('c%d' % i for i in range(1, 1000) if 'c%d' % i not in connues | prises)
        prises.add(cle)
        out.append({'cle': cle, 'label': label, 'couleur': couleur.lower(), 'type': _type({'cle': cle, 'type': type_})})
    manquants = [s['label'] for s in anciens if s['cle'] not in prises and (s['cle'] in Diplomatie.STATUTS or s['cle'] in utilises)]
    if manquants:
        raise ValueError('Impossible de retirer « %s » : catégorie par défaut, ou encore utilisée.' % manquants[0])
    return out


def regle_statuts(coterie_id, data):
    c = sg.db.session.get(Coterie, coterie_id)
    utilises = {s for s, in sg.db.session.query(Diplomatie.statut).filter(Diplomatie.coterie_id == coterie_id).distinct()}
    c.diplo_statuts = verifie_statuts(data, statuts(coterie_id), utilises)
    sg.db.session.commit()
    return c.diplo_statuts
TEXTES = ('espece', 'sortes')   # cible : un nom, pas un numéro


def liste(coterie_id):
    """Lignes de la coterie, avec le nom actuel de chaque cible"""
    rows = sg.db.session.query(Diplomatie).filter(Diplomatie.coterie_id == coterie_id).all()
    ids = lambda *genres: {int(r.cible) for r in rows if r.genre in genres}
    etres = ids('troll', 'monstre') | {r.auteur_id for r in rows if r.auteur_id}
    noms = dict(sg.db.session.query(Being.id, Being.nom).filter(Being.id.in_(etres))) if etres else {}
    guildes = dict(sg.db.session.query(Guilde.id, Guilde.nom).filter(Guilde.id.in_(ids('guilde')))) if ids('guilde') else {}
    nom = lambda r: r.cible if r.genre in TEXTES else (guildes if r.genre == 'guilde' else noms).get(int(r.cible)) or 'n° ' + r.cible
    rang = {s['cle']: i for i, s in enumerate(statuts(coterie_id))}
    return sorted(({'id': r.id, 'genre': r.genre, 'cible': r.cible, 'nom': nom(r), 'statut': r.statut, 'note': r.note, 'auteur': noms.get(r.auteur_id)} for r in rows),
                  key=lambda r: (rang.get(r['statut'], 99), r['nom'].casefold()))


def verifie(data, cles=Diplomatie.STATUTS):
    """(genre, cible, statut, note) nettoyés ; ValueError avec un message pour l'utilisateur sinon"""
    genre, cible, statut, note = (str(data.get(k) or '').strip() for k in ('genre', 'cible', 'statut', 'note'))
    if genre not in Diplomatie.GENRES or statut not in cles:
        raise ValueError('Demande invalide.')
    if not cible or len(cible) > 150:
        raise ValueError('Choisissez une cible.')
    if genre not in TEXTES:
        if not (cible.isascii() and cible.isdigit() and int(cible) < 2 ** 31):
            raise ValueError('La cible doit être un numéro.')
        cible = str(int(cible))
    if len(note) > 500:
        raise ValueError('La note est limitée à 500 caractères.')
    return genre, cible, statut, note or None


def note(coterie_id, auteur_id, data):
    """Ajoute ou remplace une ligne ; pour un trõll, une guilde ou un monstre, autant de lignes que de numéros dans la saisie
    (« 104126, 95342 ; 12 » : tout ce qui n'est pas un chiffre sépare). Un numéro inconnu de SCIZ est gardé : il s'affiche « n° … »."""
    data = dict(data or {})
    cibles = [data.get('cible')] if data.get('genre') in TEXTES else list(dict.fromkeys(re.findall(r'\d+', str(data.get('cible') or ''))))
    cles = [s['cle'] for s in statuts(coterie_id)]
    lignes = [verifie(dict(data, cible=c), cles) for c in cibles or ['']]
    q = sg.db.session.query(Diplomatie).filter(Diplomatie.coterie_id == coterie_id)
    place = MAX - q.count()
    for genre, cible, statut, texte in lignes:
        ligne = q.filter(Diplomatie.genre == genre, Diplomatie.cible == cible).first()
        if ligne is None:
            if place <= 0:
                raise ValueError('La liste est pleine (%d lignes).' % MAX)
            place -= 1
            ligne = Diplomatie(coterie_id=coterie_id, genre=genre, cible=cible)
            sg.db.session.add(ligne)
        ligne.statut, ligne.note, ligne.auteur_id = statut, texte, int(auteur_id)
    sg.db.session.commit()


def lot(coterie_id, auteur_id, data):
    """Plusieurs lignes à la fois : {'ids': [...], 'statut': ...} change leur statut, {'ids': [...], 'retire': true} les retire"""
    ids = [int(i) for i in (data or {}).get('ids') or [] if str(i).isdigit()]
    if not ids:
        raise ValueError('Aucune ligne choisie.')
    q = sg.db.session.query(Diplomatie).filter(Diplomatie.coterie_id == coterie_id, Diplomatie.id.in_(ids))
    if data.get('retire'):
        q.delete(synchronize_session=False)
    elif data.get('statut') in [s['cle'] for s in statuts(coterie_id)]:
        q.update({Diplomatie.statut: data['statut'], Diplomatie.auteur_id: int(auteur_id)}, synchronize_session=False)
    else:
        raise ValueError('Demande invalide.')
    sg.db.session.commit()


def retire(coterie_id, id_):
    sg.db.session.query(Diplomatie).filter(Diplomatie.coterie_id == coterie_id, Diplomatie.id == id_).delete()
    sg.db.session.commit()


def cherche(genre, q, coterie=None):
    """Trõlls, guildes ou monstres (ceux que la coterie connaît) par nom ou par numéro : [{'cible', 'nom'}]"""
    q = (q or '').strip()
    if genre == 'monstre':
        return [{'cible': str(i), 'nom': n + (' [%s]' % a if a else '')} for i, n, a in mob_lookup.search_mobs(coterie, q, 20)] if coterie is not None and len(q) >= 2 else []
    modele = {'troll': Troll, 'guilde': Guilde}.get(genre)
    if modele is None or len(q) < 2:
        return []
    mots = [m for m in (sg.flatten(p) for p in re.split(r'\W+', q)) if m]   # lettres et chiffres seulement : rien à échapper
    if not mots:
        return []
    filtres = [modele.id == int(q)] if q.isascii() and q.isdigit() and len(q) < 10 else [unaccent(modele.nom).ilike('%' + m + '%') for m in mots]
    return [{'cible': str(i), 'nom': n} for i, n in sg.db.session.query(modele.id, modele.nom).filter(*filtres).order_by(func.lower(modele.nom)).limit(20)]


if __name__ == '__main__':   # python3 -m modules.diplomatie
    def refuse(**d):
        try:
            verifie(d)
        except ValueError:
            return True
    assert verifie({'genre': 'troll', 'cible': ' 0104126 ', 'statut': 'ennemi', 'note': ' '}) == ('troll', '104126', 'ennemi', None)
    assert verifie({'genre': 'espece', 'cible': 'Gobelin [Jeune]', 'statut': 'surveille', 'note': 'miam'}) == ('espece', 'Gobelin [Jeune]', 'surveille', 'miam')
    assert verifie({'genre': 'sortes', 'cible': 'Mohrg', 'statut': 'ennemi'}) == ('sortes', 'Mohrg', 'ennemi', None)
    assert refuse(genre='troll', cible='abc', statut='ennemi') and refuse(genre='troll', cible='²', statut='ennemi') and refuse(genre='guilde', cible='9' * 12, statut='ami')
    assert refuse(genre='x', cible='1', statut='ami') and refuse(genre='troll', cible='1', statut='x') and refuse(genre='espece', cible='', statut='ami')
    assert refuse(genre='troll', cible='1', statut='ami', note='a' * 501)
    assert list(dict.fromkeys(re.findall(r'\d+', '104126, 95342;12\n104126 n°7'))) == ['104126', '95342', '12', '7']
    assert verifie({'genre': 'troll', 'cible': '1', 'statut': 'c1'}, ['ennemi', 'c1'])[2] == 'c1' and refuse(genre='troll', cible='1', statut='c1')
    def refuse_s(data, utilises=()):
        try:
            verifie_statuts(data, DEFAUT + [{'cle': 'c1', 'label': 'Proie', 'couleur': '#000000'}], set(utilises))
        except ValueError:
            return True
    garde = [dict(s) for s in DEFAUT]
    assert _type({'cle': 'surveille'}) == 'ennemi' and _type({'cle': 'ami'}) == 'ami' and _type({'cle': 'c1', 'type': 'ami'}) == 'ami' and _type({'cle': 'c2', 'type': 'x'}) == 'ennemi'
    r = verifie_statuts(garde[::-1] + [{'label': ' Proie ', 'couleur': '#ABCDEF'}], DEFAUT + [{'cle': 'c1', 'label': 'Proie', 'couleur': '#000000'}], set())
    assert [s['cle'] for s in r] == ['ami', 'surveille', 'ennemi', 'c2'] and r[3] == {'cle': 'c2', 'label': 'Proie', 'couleur': '#abcdef', 'type': 'ennemi'}, r
    assert refuse_s(garde[1:]) and refuse_s(garde, ['c1']) and refuse_s(garde + [{'label': '', 'couleur': '#000000'}]) and refuse_s(garde + [{'label': 'x', 'couleur': 'rouge'}])
    assert refuse_s(garde + [{'cle': 'zz', 'label': 'x', 'couleur': '#000000'}]) and refuse_s(garde + [dict(garde[0])]) and not refuse_s(garde)
    print('OK')
