#!/usr/bin/env python3
#coding: utf-8
#
# Diplomatie d'une coterie : qui elle surveille, et avec quel statut

# IMPORTS
from classes.being import Being
from classes.being_mob import Mob
from classes.being_troll import Troll
from classes.coterie_diplomatie import Diplomatie
from classes.guilde import Guilde
from modules.sql_helper import unaccent
from sqlalchemy import func
import re
import modules.globals as sg

MAX = 500   # lignes par coterie


def liste(coterie_id):
    """Lignes de la coterie, avec le nom actuel de chaque cible"""
    rows = sg.db.session.query(Diplomatie).filter(Diplomatie.coterie_id == coterie_id).all()
    ids = lambda *genres: {int(r.cible) for r in rows if r.genre in genres}
    etres = ids('troll', 'monstre') | {r.auteur_id for r in rows if r.auteur_id}
    noms = dict(sg.db.session.query(Being.id, Being.nom).filter(Being.id.in_(etres))) if etres else {}
    guildes = dict(sg.db.session.query(Guilde.id, Guilde.nom).filter(Guilde.id.in_(ids('guilde')))) if ids('guilde') else {}
    nom = lambda r: r.cible if r.genre == 'espece' else (guildes if r.genre == 'guilde' else noms).get(int(r.cible)) or 'n° ' + r.cible
    return sorted(({'id': r.id, 'genre': r.genre, 'cible': r.cible, 'nom': nom(r), 'statut': r.statut, 'note': r.note, 'auteur': noms.get(r.auteur_id)} for r in rows),
                  key=lambda r: (Diplomatie.STATUTS.index(r['statut']), r['nom'].casefold()))


def verifie(data):
    """(genre, cible, statut, note) nettoyés ; ValueError avec un message pour l'utilisateur sinon"""
    genre, cible, statut, note = (str(data.get(k) or '').strip() for k in ('genre', 'cible', 'statut', 'note'))
    if genre not in Diplomatie.GENRES or statut not in Diplomatie.STATUTS:
        raise ValueError('Demande invalide.')
    if not cible or len(cible) > 150:
        raise ValueError('Choisissez une cible.')
    if genre != 'espece':
        if not (cible.isascii() and cible.isdigit() and int(cible) < 2 ** 31):
            raise ValueError('La cible doit être un numéro.')
        cible = str(int(cible))
    if len(note) > 500:
        raise ValueError('La note est limitée à 500 caractères.')
    return genre, cible, statut, note or None


def note(coterie_id, auteur_id, data):
    """Ajoute ou remplace une ligne"""
    genre, cible, statut, texte = verifie(data)
    q = sg.db.session.query(Diplomatie).filter(Diplomatie.coterie_id == coterie_id)
    ligne = q.filter(Diplomatie.genre == genre, Diplomatie.cible == cible).first()
    if ligne is None:
        modele = {'troll': Troll, 'guilde': Guilde, 'monstre': Mob}.get(genre)
        if modele and sg.db.session.get(modele, int(cible)) is None:
            raise ValueError('SCIZ ne connaît pas ce numéro.')
        if q.count() >= MAX:
            raise ValueError('La liste est pleine (%d lignes).' % MAX)
        ligne = Diplomatie(coterie_id=coterie_id, genre=genre, cible=cible)
        sg.db.session.add(ligne)
    ligne.statut, ligne.note, ligne.auteur_id = statut, texte, int(auteur_id)
    sg.db.session.commit()


def retire(coterie_id, id_):
    sg.db.session.query(Diplomatie).filter(Diplomatie.coterie_id == coterie_id, Diplomatie.id == id_).delete()
    sg.db.session.commit()


def cherche(genre, q):
    """Trõlls ou guildes par nom ou par numéro : [{'cible', 'nom'}]"""
    modele = {'troll': Troll, 'guilde': Guilde}.get(genre)
    q = (q or '').strip()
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
    assert refuse(genre='troll', cible='abc', statut='ennemi') and refuse(genre='troll', cible='²', statut='ennemi') and refuse(genre='guilde', cible='9' * 12, statut='ami')
    assert refuse(genre='x', cible='1', statut='ami') and refuse(genre='troll', cible='1', statut='x') and refuse(genre='espece', cible='', statut='ami')
    assert refuse(genre='troll', cible='1', statut='ami', note='a' * 501)
    print('OK')
