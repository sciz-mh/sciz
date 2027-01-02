#!/usr/bin/env python3
#coding: utf-8

# Échos de chasse : un admin désigne des proies (monstres, ou trõlls hors coterie) à des trõlls de sa coterie.
# Une proie disparaît à sa mort (voir event_battle), sinon au bout de trois jours.

# IMPORTS
import datetime
from sqlalchemy import func, text
from sqlalchemy.dialects.postgresql import insert
from classes.being import Being
from classes.echo import EchoGroupe, Proie
from modules import carte, recap
import modules.globals as sg

JOURS = 3
TEINTES = ('#8a0000', '#004395', '#005725', '#7c6702', '#573319', '#484848', '#582493', '#005860', '#800953', '#9a4901')   # les mêmes que dans l'extension ; la première, le rouge de SCIZ, vaut aussi pour un écho sans couleur


# Les proies données ensemble forment un écho de chasse : elles ont la même date
def _cle(p):
    return p.creation_datetime.isoformat()


# LIRE
def _actives(*filtres):
    """Ni expirées, ni mortes"""
    return sg.db.session.query(Proie).filter(Proie.expiration > datetime.datetime.now(), *filtres).filter(
        text('not exists (select 1 from sciz.being_mob m where m.id = echo_proie.mob_id and m.mort)')).order_by(Proie.creation_datetime, Proie.rang.nullslast(), Proie.mob_id, Proie.troll_id)


def paires(user_id, coteries, admin):
    """{coterie : [[monstre, trõll, écho, version de l'écho]]}, par priorité : ses proies, et celles de tous là où il est admin"""
    out = {c.id: [] for c in coteries}
    if out:
        for p in _actives(Proie.coterie_id.in_(list(out)), (Proie.troll_id == user_id) | Proie.coterie_id.in_(list(admin))):
            out[p.coterie_id].append([p.mob_id, p.troll_id, _cle(p), p.expiration.isoformat() + (p.couleur or '')])
    return out


def liste(hook, user_id):
    """Les proies que ce trõll peut voir, avec leur état et leur dernière position connus de la coterie"""
    coterie, user_id = hook.coterie, int(user_id)
    membres = {p.user_id: p.user.troll.nom for p in coterie.partages_actifs or []}
    q = [Proie.coterie_id == coterie.id, Proie.troll_id.in_(list(membres))]
    groupes = {}   # {id : [nom, ses trõlls]}, pour les admins
    if coterie.has_partage(user_id, True):
        groupes = {g.id: [g.nom, g.trolls or []] for g in sg.db.session.query(EchoGroupe).filter(EchoGroupe.coterie_id == coterie.id)}
    else:
        q.append(Proie.troll_id == user_id)
    out = {}
    for p in _actives(*q):
        d = out.setdefault(p.mob_id, {'id': p.mob_id, 'nom': p.nom, 'tous': len(membres), 'noms': {}, 'echos': {}})
        d['noms'][p.troll_id] = membres[p.troll_id] or str(p.troll_id)
        d['echos'][_cle(p)] = {'couleur': p.couleur, 'par': membres.get(p.auteur_id), 'le': p.creation_datetime.strftime('%d/%m %Hh%M'),
                                  'groupes': [groupes[g] for g in p.groupes or [] if g in groupes]}
    noms = dict(sg.db.session.query(Being.id, Being.nom).filter(Being.id.in_(list(out))).all())
    etats, ou = recap.blesses(hook, list(out)), carte.positions_connues(coterie, list(out))
    for i, d in out.items():
        d.update(ou.get(i, {}), etat=etats.get(i))
        if noms.get(i) and d['nom'].startswith('Créature'):   # vue floue dans le jeu : le vrai nom, si on l'a
            d['nom'] = noms[i]
    return list(out.values())


def choix(coterie):
    """À qui un admin peut les donner, et les échos de chasse qu'il peut modifier"""
    echos = {}
    for p in _actives(Proie.coterie_id == coterie.id):
        e = echos.setdefault(_cle(p), {'cle': _cle(p), 'le': p.creation_datetime.strftime('%d/%m %Hh%M'), 'couleur': p.couleur, 'groupes': p.groupes or [], 'proies': set(), 'trolls': set()})
        e['proies'].add(p.mob_id)
        e['trolls'].add(p.troll_id)
    return {'echos': [dict(e, proies=len(e['proies']), trolls=sorted(e['trolls'])) for e in echos.values()],
            'membres': sorted(({'id': p.user_id, 'nom': p.user.troll.nom or str(p.user_id)} for p in coterie.partages_actifs or []), key=lambda m: m['nom'].lower()),
            'groupes': [{'id': g.id, 'nom': g.nom, 'trolls': g.trolls or []} for g in sg.db.session.query(EchoGroupe).filter(EchoGroupe.coterie_id == coterie.id).order_by(func.lower(EchoGroupe.nom))]}


# ÉCRIRE (admins de la coterie : vérifié par l'appelant)
def donne(coterie, auteur_id, data):
    """Un nouvel écho de chasse, ou des proies en plus (mobs), en moins (sans) et d'autres réglages pour celui que désigne data['echo']"""
    data = data if isinstance(data, dict) else {}
    entier = lambda v: type(v) is int and 0 < v < 2 ** 31
    liste_de = lambda k: data.get(k) if isinstance(data.get(k), list) else []
    membres = {p.user_id for p in coterie.partages_actifs or []}
    mobs = {m['id']: ' '.join(str(m.get('nom') or '').split())[:120] or 'N° %d' % m['id']
            for m in liste_de('mobs') if isinstance(m, dict) and entier(m.get('id')) and m['id'] not in membres}
    s, now = sg.db.session, datetime.datetime.now()
    creation, auteur, avant, couleur = now, int(auteur_id), None, None
    if data.get('echo'):
        avant = s.query(Proie).filter(Proie.coterie_id == coterie.id, Proie.creation_datetime == datetime.datetime.fromisoformat(data['echo']), Proie.expiration > now)
        lignes = avant.order_by(Proie.rang.nullslast(), Proie.mob_id).all()
        if not lignes:
            raise ValueError("Cet écho de chasse n'existe plus.")
        creation, auteur, couleur = lignes[0].creation_datetime, lignes[0].auteur_id, lignes[0].couleur
        sans = set(map(str, liste_de('sans')))
        restent = {p.mob_id: p.nom for p in lignes if str(p.mob_id) not in sans}
        mobs = {**restent, **{m: nom for m, nom in mobs.items() if m not in restent}}   # les nouvelles passent après
        if not mobs:   # plus aucune proie : plus d'écho
            return retire(coterie, echo=data['echo'])
    else:   # la première teinte libre ; toutes prises : la moins portée
        prises = [c or TEINTES[0] for c, in s.query(Proie.couleur).filter(Proie.coterie_id == coterie.id, Proie.expiration > now).group_by(Proie.creation_datetime, Proie.couleur)]
        couleur = min(TEINTES, key=prises.count)
    if not 1 <= len(mobs) <= 500:   # garde-fou contre un envoi démesuré
        raise ValueError('Choisissez des proies.')
    # « tous », « groupe:5 », « troll:104126 »
    choisis = {str(x) for x in liste_de('pour')}
    vises = {m for m in membres if 'tous' in choisis or 'troll:%d' % m in choisis}
    groupes = []
    for i, trolls in sg.db.session.query(EchoGroupe.id, EchoGroupe.trolls).filter(EchoGroupe.coterie_id == coterie.id):
        if 'groupe:%d' % i in choisis and 'tous' not in choisis:
            vises |= set(trolls) & membres
            groupes.append(i)
    if not vises:
        raise ValueError('Choisissez à qui donner ces proies.')
    s.query(Proie).filter(Proie.coterie_id == coterie.id, Proie.expiration <= now).delete()
    if avant is not None:   # remplacé en entier : un trõll décoché ne l'a plus
        avant.delete()
    commun = dict(coterie_id=coterie.id, auteur_id=auteur, groupes=groupes, couleur=couleur, creation_datetime=creation, expiration=now + datetime.timedelta(days=JOURS))
    q = insert(Proie).values([dict(commun, troll_id=t, mob_id=m, nom=nom, rang=rang) for t in sorted(vises) for rang, (m, nom) in enumerate(mobs.items(), 1)])
    s.execute(q.on_conflict_do_update(constraint='echo_proie_pkey', set_={c: q.excluded[c] for c in ('nom', 'rang', 'couleur', 'auteur_id', 'groupes', 'creation_datetime', 'expiration')}))
    s.commit()


def colore(coterie, echo, couleur):
    if couleur not in TEINTES:
        raise ValueError('Couleur inconnue.')
    sg.db.session.query(Proie).filter(Proie.coterie_id == coterie.id, Proie.creation_datetime == datetime.datetime.fromisoformat(echo)).update({'couleur': couleur})
    sg.db.session.commit()


def suit_groupe(coterie, groupe_id, avant, apres):
    """Un groupe a changé : ses échos de chasse vont aux nouveaux et quittent les partis, comme les échos ordinaires.
    shortcut: un trõll choisi aussi à part perd la proie en quittant le groupe ; retenir les trõlls choisis à part si cela gêne"""
    s, avant, apres = sg.db.session, set(avant), set(apres)
    if avant == apres:
        return
    groupes = {g.id: g.trolls for g in s.query(EchoGroupe).filter(EchoGroupe.coterie_id == coterie.id)}
    echos = {}
    for p in _actives(Proie.coterie_id == coterie.id, Proie.groupes.contains([groupe_id])):
        echos.setdefault(p.creation_datetime, []).append(p)
    for lignes in echos.values():
        for t in apres - avant - {p.troll_id for p in lignes}:
            for p in {p.mob_id: p for p in lignes}.values():
                s.add(Proie(troll_id=t, **{c: getattr(p, c) for c in ('coterie_id', 'mob_id', 'nom', 'auteur_id', 'creation_datetime', 'expiration', 'groupes', 'rang', 'couleur')}))
        for p in lignes:
            if p.troll_id in avant - apres and not any(p.troll_id in groupes.get(g, ()) for g in p.groupes):
                s.delete(p)


def ordonne(coterie, echo, ordre):
    """Les priorités des proies d'un écho de chasse ; celles que l'ordre oublie (ajoutées entre-temps) passent à la fin"""
    lignes = sg.db.session.query(Proie).filter(Proie.coterie_id == coterie.id, Proie.creation_datetime == datetime.datetime.fromisoformat(echo)).order_by(Proie.rang.nullslast(), Proie.mob_id).all()
    connues = list(dict.fromkeys(p.mob_id for p in lignes))
    voulu = [m for m in dict.fromkeys(ordre if isinstance(ordre, list) else []) if m in connues]
    rangs = {m: i for i, m in enumerate(voulu + [m for m in connues if m not in voulu], 1)}
    for p in lignes:
        p.rang = rangs[p.mob_id]
    sg.db.session.commit()


def retire(coterie, mob_id=None, echo=None):
    """Une proie d'un écho de chasse, ou l'écho entier. Sans proie, il n'existe plus"""
    q = sg.db.session.query(Proie).filter(Proie.coterie_id == coterie.id)
    if mob_id is not None:
        q = q.filter(Proie.mob_id == int(mob_id))
    if echo is not None:
        q = q.filter(Proie.creation_datetime == datetime.datetime.fromisoformat(echo))
    if mob_id is None and echo is None:
        raise ValueError('Rien à retirer.')
    q.delete()
    sg.db.session.commit()
