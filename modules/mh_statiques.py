#!/usr/bin/env python
# -*- coding: utf-8 -*-

# Scripts publics statiques de MountyHall (https://sp.mountyhall.com) : équipement, gigots, mouches, gowaps, tanières.
# MountyHall en permet 10 par trõll en 24 heures glissantes, tous outils confondus. Le trõll règle ce que SCIZ en fait
# automatiquement (au plus 8) ; un admin de ses coteries peut en faire 2 de plus.
# Rythme : équipement, gigots, tanière et gowaps une fois par jour, mouches une fois par semaine,
# grandes tanières une fois par jour et PAR GUILDE (même contenu pour tous ses membres : un seul les demande).
#
# Où sont les choses :
# - objets : tresor (numéro, type) + tresor_private (vu par celui qui a fait l'appel), avec emplacement
#   ('equipement', 'taniere', 'grande_taniere', 'gowap') et contenant_id (le trõll, la tanière ou le gowap) ;
#   un objet qui n'est plus dans le dernier appel perd son emplacement (il n'est pas effacé)
# - tanières : lieu (son numéro MountyHall), owner_id le trõll, guilde_id pour une grande tanière, stock_vu_at
# - gowaps : being_mob_private.owner_id ; mouches : table mouche ; gigots : being_troll_private.gg

from sqlalchemy import text
from classes.mouche import Mouche  # noqa: F401 (table mouche connue de l'ORM)
from classes.tresor_private import EFFET_MAX
import modules.globals as sg
from psycopg2.extras import execute_values
import datetime, html, re, requests

MAX_STA = 10        # limite de MountyHall
MAX_STA_SOI = 5     # le plus que le trõll peut régler (appels automatiques seulement)
MAX_STA_ADMIN = 2   # marge gardée sous la limite de MountyHall
STA_DEFAUT = 5      # le maximum réglable, à la première saisie du mot de passe

SCRIPTS = {'Equipement': 'SP_Equipement.php', 'Gigots': 'SP_Gigots.php', 'Tanieres': 'SP_Tanieres.php',
           'Gowaps': 'SP_Gowaps.php', 'Mouche': 'SP_Mouche.php', 'GrandesTanieres': 'SP_GrandesTanieres.php'}
FREQUENCE = {'Equipement': 1, 'Gigots': 1, 'Tanieres': 1, 'Gowaps': 1, 'Mouche': 7, 'GrandesTanieres': 1}   # en jours
def partage_requis(emplacement, equipe=None):
    """Le partage (colonne de user_partage) qui ouvre un objet rangé à la coterie : l'équipement porté va avec le profil,
    le sac, la tanière et le chargement des gowaps avec l'inventaire, les grandes tanières avec l'inventaire de guilde.
    Les mouches et les gowaps eux-mêmes (sans chargement) vont avec le profil."""
    if emplacement == 'equipement':
        return 'sharingProfile' if equipe and equipe > 0 else 'sharingInventaire'
    return {'taniere': 'sharingInventaire', 'gowap': 'sharingInventaire', 'grande_taniere': 'sharingInventaireGuilde'}.get(emplacement)


EMPLACEMENT = {'Equipement': 'equipement', 'Taniere': 'taniere', 'GrandeTaniere': 'grande_taniere', 'Gowap': 'gowap'}


# LECTURE (sans base, testée plus bas)

def _c(s, n):
    """Coupé à n octets : la base compte les octets, pas les lettres"""
    return s.strip().encode()[:n].decode('utf-8', 'ignore')


def _int(s, defaut=None):
    try:
        return int(s)
    except (TypeError, ValueError):
        return defaut


def objet(ligne, queue):
    """Une ligne d'objet. Équipement : id;équipé;type;identifié;nom;templates;effet;poids (queue 1).
    Tanière : id;;type;identifié;nom;templates;effet;poids;réservé à;prix (queue 3). Un « ; » dans l'effet est recollé."""
    c = ligne.split(';')
    if len(c) < 7 + queue or not c[0].strip().isdigit():
        return None
    tete, effet, fin = c[:6], re.sub(r'\s+', ' ', re.sub(r'<br\s*/?>', ' ', ';'.join(c[6:len(c) - queue]))), c[len(c) - queue:]
    o = {'id': int(tete[0]), 'equipe': _int(tete[1]), 'type': _c(tete[2], 150), 'identifie': tete[3].strip() == '1',
         'nom': _c(tete[4], 250), 'templates': _c(tete[5], 250), 'effet': _c(effet, EFFET_MAX), 'poids': _c(fin[0], 50),
         'reserve': None, 'prix': None}
    if queue == 3:
        o['reserve'] = _int(fin[1]) if _int(fin[1], -1) > 0 else None
        o['prix'] = _int(fin[2]) or None
    return o


def blocs(texte, genre):
    """Réponse en blocs « #DEBUT Taniere id;x;y;n;… … #FIN Taniere id » (tanières, gowaps), ou sans bloc (équipement).
    [{'genre', 'id', 'x', 'y', 'n', 'objets': […]}]"""
    out, cur, reste = [], None, ''
    queue = lambda g: 3 if g in ('Taniere', 'GrandeTaniere') else 1
    for ligne in html.unescape(texte).splitlines():
        ligne = ligne.strip()
        if reste:   # description sur plusieurs lignes (« <br /> ») : on recolle jusqu'à avoir tous les champs
            ligne, reste = reste + ' ' + ligne, ''
        m = re.match(r'#DEBUT (\w+) (\d+)(.*)', ligne)
        if m:
            c = m.group(3).split(';')
            cur = {'genre': m.group(1), 'id': int(m.group(2)), 'x': _int(c[1] if len(c) > 1 else None), 'y': _int(c[2] if len(c) > 2 else None),
                   'n': _int(c[3] if len(c) > 3 else None), 'objets': []}
            out.append(cur)
        elif ligne.startswith('#FIN'):
            cur = None
        elif ligne:
            if cur is None:
                cur = {'genre': genre, 'id': None, 'objets': []}
                out.append(cur)
            o = objet(ligne, queue(cur['genre']))
            if o:
                cur['objets'].append(o)
            elif re.match(r'\d+;', ligne):
                reste = ligne
    return out


def mouches(texte):
    """id;nom;type;âge;présence → [{…}]"""
    out = []
    for ligne in html.unescape(texte).splitlines():
        c = ligne.strip().split(';')
        if len(c) >= 5 and c[0].isdigit():
            out.append({'id': int(c[0]), 'nom': _c(c[1], 100) or None, 'type': _c(c[2], 50), 'age': _int(c[3]), 'presence': _c(c[4], 10)})
    return out


# APPEL

def compte(user_id, heures=24):
    """Appels statiques des dernières 24 heures, réussis ou non : MountyHall les compte tous"""
    return sg.db.session.execute(text("select count(*) from sciz.user_mh_call where user_id = :u and type = 'Statique' and time > now() - make_interval(hours => :h)"),
                                 {'u': user_id, 'h': heures}).scalar()


def guilde_de(user):
    """Guilde du trõll, sinon celle des grandes tanières qu'il a déjà rapportées"""
    g = sg.db.session.execute(text('select guilde_id from sciz.being_troll where id = :u'), {'u': user.id}).scalar()
    return g or sg.db.session.execute(text("select guilde_id from sciz.lieu where stock_par = :u and guilde_id is not null limit 1"), {'u': user.id}).scalar()


def dus(user):
    """Scripts à appeler maintenant pour ce trõll, dans l'ordre"""
    derniers = dict(sg.db.session.execute(text(
        "select nom, max(time) from sciz.user_mh_call where user_id = :u and type = 'Statique' and status = 0 group by 1"), {'u': user.id}).fetchall())
    now = datetime.datetime.now()
    out = [s for s in SCRIPTS if s != 'GrandesTanieres' and (derniers.get(s) is None or now - derniers[s] > datetime.timedelta(days=FREQUENCE[s], minutes=-30))]
    out.sort(key=lambda s: derniers.get(s) or datetime.datetime.min)   # le plus ancien d'abord : à 1 appel par jour, chacun son tour
    g = guilde_de(user)
    # Grandes tanières : une fois par jour pour toute la guilde, quel que soit le membre qui les a rapportées
    frais = g and sg.db.session.execute(text("select max(stock_vu_at) > now() - interval '23 hours 30 minutes' from sciz.lieu where guilde_id = :g"), {'g': g}).scalar()
    if not frais and (g or derniers.get('GrandesTanieres') is None or now - derniers['GrandesTanieres'] > datetime.timedelta(hours=23, minutes=30)):
        out.append('GrandesTanieres')
        out.sort(key=lambda s: derniers.get(s) or datetime.datetime.min)
    return out


def appelle(user, script, manual=False):
    """Un appel statique : enregistre l'appel, puis ce qu'il rapporte. True si MountyHall a répondu sans erreur."""
    from classes.user_mh_call import MhCall
    now = datetime.datetime.now()
    url = 'https://%s/%s' % (sg.conf[sg.CONF_MH_SECTION][sg.CONF_SP_URL], SCRIPTS[script])
    appel = MhCall(user_id=user.id, nom=script, type='Statique', time=now, status=0, manual=manual)
    texte = None
    try:
        # Pas de nouvel essai : chaque essai coûterait un appel. Les grandes tanières mettent près d'une minute.
        r = requests.get(url, params={sg.conf[sg.CONF_MH_SECTION][sg.CONF_SP_ID]: user.id, sg.conf[sg.CONF_MH_SECTION][sg.CONF_SP_APIKEY]: user.mh_api_key},
                         timeout=(15, 600))
        texte = sg.texte_mh(r) if r.status_code == 200 else None
        if texte is None:
            appel.status = 4
        elif texte.lstrip().startswith('Erreur'):
            appel.status = _int(texte.strip()[7:8], 4)
    except Exception as e:
        sg.logger.warning('Appel statique %s du trõll %s : %s' % (script, user.id, e))
        appel.status = 4
    sg.db.upsert(appel)
    if appel.status != 0:
        sg.logger.warning('Erreur %s pour le script statique %s du trõll %s' % (appel.status, script, user.id))
        return False
    try:
        enregistre(user, script, texte, now)
        sg.db.session.commit()
    except Exception as e:
        sg.logger.exception(e)
        sg.db.session.rollback()
        return False
    sg.logger.info('Script statique %s du trõll %s enregistré' % (script, user.id))
    return True


# ENREGISTREMENT

def enregistre(user, script, texte, now):
    s = sg.db.session
    if script == 'Gigots':
        s.execute(text('update sciz.being_troll_private set gg = :g where troll_id = :u and viewer_id = :u'), {'g': _int(texte.strip()), 'u': user.id})
    elif script == 'Mouche':
        ms = mouches(texte)
        for m in ms:
            s.execute(text('insert into sciz.mouche (id, owner_id, nom, type, age, presence, vu_at) values (:id, :o, :nom, :type, :age, :presence, :t) '
                           'on conflict (id) do update set owner_id = :o, nom = :nom, type = :type, age = :age, presence = :presence, vu_at = :t'),
                      {**m, 'o': user.id, 't': now})
        s.execute(text('delete from sciz.mouche where owner_id = :u and not (id = any(:i))'), {'u': user.id, 'i': [m['id'] for m in ms]})
    else:
        genre = {'Equipement': 'Equipement', 'Tanieres': 'Taniere', 'GrandesTanieres': 'GrandeTaniere', 'Gowaps': 'Gowap'}[script]
        bs = blocs(texte, genre)
        if genre == 'Equipement' and not bs:
            bs = [{'genre': 'Equipement', 'id': None, 'objets': []}]
        for b in bs:
            _bloc(user, b, now)
        # Contenants disparus (tanière fermée, gowap parti) : leurs objets perdent leur emplacement
        vus = [b['id'] for b in bs if b['id']]
        empl = EMPLACEMENT.get(genre)
        if genre in ('Taniere', 'Gowap'):
            s.execute(text('update sciz.tresor_private set emplacement = null, contenant_id = null where viewer_id = :u and emplacement = :e and not (contenant_id = any(:c))'),
                      {'u': user.id, 'e': empl, 'c': vus})
        if genre == 'Gowap':
            s.execute(text('update sciz.being_mob_private set owner_id = null where owner_id = :u and not (mob_id = any(:c))'), {'u': user.id, 'c': vus})


def _bloc(user, b, now):
    s = sg.db.session
    genre, empl = b['genre'], EMPLACEMENT.get(b['genre'])
    if empl is None:
        return
    contenant = user.id if genre == 'Equipement' else b['id']
    if genre in ('Taniere', 'GrandeTaniere'):
        g = None
        if genre == 'GrandeTaniere':
            nom = s.execute(text('select nom from sciz.lieu where id = :i'), {'i': b['id']}).scalar() or ''
            m = re.search(r'\((\d+)\)\s*$', nom)   # « Makhno (4221) » : numéro de la guilde
            g = int(m.group(1)) if m else s.execute(text('select guilde_id from sciz.being_troll where id = :u'), {'u': user.id}).scalar()
        # Lieu déjà connu (vu dans une vue) : on garde son nom. Sinon créé sans date de vue, donc absent de la carte de tous.
        s.execute(text("insert into sciz.lieu (id, nom, type, pos_x, pos_y, pos_n, owner_id, guilde_id, stock_vu_at, stock_par, destroyed) "
                       "values (:i, :nom, 'Lieu', :x, :y, :n, :o, :g, :t, :u, false) on conflict (id) do update set "
                       "owner_id = coalesce(:o, sciz.lieu.owner_id), guilde_id = coalesce(:g, sciz.lieu.guilde_id), stock_vu_at = :t, stock_par = :u, "
                       "pos_x = coalesce(sciz.lieu.pos_x, :x), pos_y = coalesce(sciz.lieu.pos_y, :y), pos_n = coalesce(sciz.lieu.pos_n, :n)"),
                  {'i': b['id'], 'nom': 'Tanière' if genre == 'Taniere' else 'Grande Tanière', 'x': b['x'], 'y': b['y'], 'n': b['n'],
                   'o': user.id if genre == 'Taniere' else None, 'g': g, 't': now, 'u': user.id})
    if genre == 'Gowap':
        s.execute(text('update sciz.being_mob_private set owner_id = :u where mob_id = :i'), {'u': user.id, 'i': b['id']})
    objets = b['objets']
    # Grande tanière : rangée sous un seul trõll (le premier qui l'a rapportée), sinon chaque membre qui la relève la dupliquerait
    viewer = user.id
    if genre == 'GrandeTaniere':
        viewer = s.execute(text("select viewer_id from sciz.tresor_private where emplacement = 'grande_taniere' and contenant_id = :c limit 1"), {'c': contenant}).scalar() or user.id
    if objets:
        # execute_values : une grande tanière de guilde fait 30 000 objets, une requête par objet prendrait deux minutes
        cur = s.connection().connection.cursor()
        execute_values(cur, 'insert into sciz.tresor (id, type, destroyed) values %s on conflict (id) do update set type = excluded.type, destroyed = false where (sciz.tresor.type, sciz.tresor.destroyed) is distinct from (excluded.type, false)',
                       [(o['id'], o['type'], False) for o in objets], page_size=2000)
        execute_values(cur, 'insert into sciz.tresor_private (tresor_id, viewer_id, owner_id, nom, templates, effet, poids, mithril, emplacement, contenant_id, equipe, prix, reserve_pour, identifie, stock_vu_at) '
                       'values %s on conflict (tresor_id, viewer_id) do update set owner_id = excluded.owner_id, '
                       "nom = coalesce(nullif(excluded.nom, ''), sciz.tresor_private.nom), templates = coalesce(nullif(excluded.templates, ''), sciz.tresor_private.templates), "
                       "effet = coalesce(nullif(excluded.effet, ''), sciz.tresor_private.effet), poids = excluded.poids, mithril = excluded.mithril, emplacement = excluded.emplacement, "
                       'contenant_id = excluded.contenant_id, equipe = excluded.equipe, prix = excluded.prix, reserve_pour = excluded.reserve_pour, identifie = excluded.identifie, stock_vu_at = excluded.stock_vu_at '
                       # Inchangé : pas réécrit (stock_vu_at est la date du dernier changement ; celle du relevé est sur le lieu ou l'appel)
                       'where (sciz.tresor_private.owner_id, sciz.tresor_private.poids, sciz.tresor_private.emplacement, sciz.tresor_private.contenant_id, sciz.tresor_private.equipe, '
                       'sciz.tresor_private.prix, sciz.tresor_private.reserve_pour, sciz.tresor_private.identifie, sciz.tresor_private.effet) is distinct from '
                       '(excluded.owner_id, excluded.poids, excluded.emplacement, excluded.contenant_id, excluded.equipe, excluded.prix, excluded.reserve_pour, excluded.identifie, '
                       "coalesce(nullif(excluded.effet, ''), sciz.tresor_private.effet))",
                       [(o['id'], viewer, None if genre == 'GrandeTaniere' else user.id, o['nom'], o['templates'], o['effet'], o['poids'], 'Mithril' in o['templates'],
                         empl, contenant, o['equipe'], o['prix'], o['reserve'], o['identifie'], now) for o in objets], page_size=2000)
    # Partis depuis le dernier appel. Grande tanière : quel que soit le membre qui avait rapporté l'objet.
    s.execute(text('update sciz.tresor_private set emplacement = null, contenant_id = null, equipe = null, stock_vu_at = :t where emplacement = :e and contenant_id = :c '
                   'and not (tresor_id = any(:ids))' + ('' if genre == 'GrandeTaniere' else ' and viewer_id = :u')),
              {'e': empl, 'c': contenant, 't': now, 'u': user.id, 'ids': [o['id'] for o in objets]})


if __name__ == '__main__':
    assert partage_requis('equipement', 16) == 'sharingProfile' and partage_requis('equipement', -2) == 'sharingInventaire'
    assert partage_requis('gowap', -2) == 'sharingInventaire' and partage_requis('grande_taniere') == 'sharingInventaireGuilde'
    e = blocs("6164381;32;Bottes;1;Jambières en maille;de la Salamandre en Mithril;REG : +0\\+1 | RM : +10 %;10\n"
              "16813021;-2;Potion;1;Voï'Pu'Rin;;VUE : -50 | Durée : 2 tours;2.5\n", 'Equipement')
    assert len(e) == 1 and e[0]['id'] is None and [o['id'] for o in e[0]['objets']] == [6164381, 16813021], e
    assert e[0]['objets'][0]['equipe'] == 32 and e[0]['objets'][0]['poids'] == '10' and e[0]['objets'][1]['equipe'] == -2
    t = blocs("#DEBUT GrandeTaniere 427951;-85;69;-1;30571\n15175582;;Anneau;1;Anneau de protection;;Aucune;3;67430;0\n"
              "16405179;;Potion;0;;;;Une Plum';-1;0\n1;;Arme;1;Lame;;ATT : +1; DEG : +2;5;-1;120\n#FIN GrandeTaniere 427951\n"
              "#DEBUT GrandeTaniere 4190597;-67;-64;-66;9908\n#FIN GrandeTaniere 4190597\n", 'GrandeTaniere')
    assert [(b['id'], b['x'], b['y'], b['n'], len(b['objets'])) for b in t] == [(427951, -85, 69, -1, 3), (4190597, -67, -64, -66, 0)], t
    a, p, l = t[0]['objets']
    assert a['reserve'] == 67430 and a['prix'] is None and p['reserve'] is None and p['poids'] == "Une Plum'" and not p['identifie']
    assert l['effet'] == 'ATT : +1; DEG : +2' and l['prix'] == 120, l
    m = blocs("#DEBUT Taniere 5;1;2;3;0\n12518629;;Conteneur;1;Trousse;;Une trousse.\n<br />\n<br />Par Ghorghor (57593);3;-1;0\n7;;Anneau;1;A;;B;3;-1;0\n#FIN Taniere 5", 'Taniere')
    assert [(o['id'], o['effet'], o['poids']) for o in m[0]['objets']] == [(12518629, 'Une trousse. Par Ghorghor (57593)', '3'), (7, 'B', '3')], m
    g = blocs('#DEBUT Gowap 960321;-67;0;-73;182;0;2026-12-21 23:13:04\n#FIN Gowap 960321\n', 'Gowap')
    assert g == [{'genre': 'Gowap', 'id': 960321, 'x': -67, 'y': 0, 'n': -73, 'objets': []}], g
    assert mouches('639189;;Crobate;4732;LA\n803826;Zézette;Nabolisant;267;LA\n') == [
        {'id': 639189, 'nom': None, 'type': 'Crobate', 'age': 4732, 'presence': 'LA'}, {'id': 803826, 'nom': 'Zézette', 'type': 'Nabolisant', 'age': 267, 'presence': 'LA'}]
    print('OK')
