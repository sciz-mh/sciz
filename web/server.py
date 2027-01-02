#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from classes.user import User
from classes.user_mh_call import MhCall
from classes.user_partage import Partage
from classes.coterie import Coterie, ToutesCoteries
from classes.echo import CompteDiscord
from classes.coterie_hook import Hook
from classes.being import Being
from classes.being_troll import Troll
from classes.being_troll_private import TrollPrivate
from classes.being_mob import Mob
from classes.being_mob_meta import MetaMob
from classes.being_mob_private import MobPrivate
from classes.tresor import Tresor
from classes.tresor_private import TresorPrivate
from classes.champi import Champi
from classes.champi_private import ChampiPrivate
from classes.lieu import Lieu
from classes.event import Event, mail_lisible
from classes.event_cdm import cdmEvent
from modules.mh_caller import MhCaller
from modules.sql_helper import unaccent
from modules import carte, desktop, diplomatie, echos, proies, mh_statiques, mob_lookup, recap, stats, troll_lookup
from functools import wraps
from flask import Flask, render_template, jsonify, request, make_response, redirect, session
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity, get_jwt
from flask_jwt_extended.exceptions import NoAuthorizationError
from sqlalchemy import func, or_, and_, text
from itsdangerous import BadSignature, URLSafeTimedSerializer
from oauthlib.oauth2 import WebApplicationClient
import datetime, gzip, html, json, re, sys, logging
import modules.globals as sg
import traceback

MAX_SP_DYN = 24          # limite de MountyHall, tous outils confondus, en 24 heures glissantes
MAX_SP_DYN_SOI = 20      # ce que le trõll peut faire lui-même avec SCIZ
MAX_SP_DYN_ADMIN = 4     # au-delà de sa limite, ce qu'un admin de ses coteries peut ajouter
import requests
import secrets

# WEBAPP DEFINITION
webapp = Flask('SCIZ', static_folder='./web/dist-public/static', template_folder='./web/dist-public/template')
jwt = JWTManager()

# WEBAPP CONFIG
#@webapp.before_first_request   # deprecated
#def configure():
with webapp.app_context():
    # SCIZ startup

    # on passe ici pour les scripts qui n'ont rien à voir avec le WEB. On exclut les scripts lancés avec sciz.py
    if ('sciz.py' not in sys.argv[0]):
        if (sg.sciz is None):
            try:
                from sciz import SCIZ
                sciz = SCIZ('confs/sciz_main.yaml', 'INFO')
                sg.logger.info('The bats woke up!')
                sg.logger.info('Starting the web server from %s in server.py...', sys.argv[0])
                sg.logger = logging.getLogger('server')
            except Exception as e:
                print('The bats went sick. Check the log file?', file=sys.stderr)
                if sg.logger is not None:
                    sg.logger.exception(e)
                else:
                    traceback.print_exc()
                sys.exit(1)
        # Setup
        webapp.config['SECRET_KEY'] = sg.conf[sg.CONF_WEB_SECTION][sg.CONF_WEB_SECRET]
        webapp.config['JWT_SECRET_KEY'] = sg.conf[sg.CONF_WEB_SECTION][sg.CONF_WEB_SECRET]
        webapp.config['JWT_TOKEN_LOCATION'] = 'headers'
        webapp.config['JWT_HEADER_NAME'] = 'Authorization'
        webapp.config['JWT_HEADER_TYPE'] = ''
        webapp.config['JWT_IDENTITY_CLAIM'] = 'identity'
        webapp.config['JWT_VERIFY_SUB'] = False
        webapp.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
        webapp.config['SESSION_COOKIE_NAME'] = 'sciz_oauth'   # ni « session » (peut être celui d'un autre site du même domaine), ni « sciz_session » (le jeton du site)
        webapp.config['SESSION_COOKIE_SECURE'] = True
        jwt.init_app(webapp)

@webapp.errorhandler(500)
def internal_error(error):
    sg.db.session.rollback()
    # Une route d'API qui plante doit le dire (500 en JSON), pas renvoyer la page du site en « 200 OK »
    if request.path.startswith('/api/'):
        return jsonify(message='Une erreur est survenue...'), 500
    return render_template('index.html'), 500

# SESSION RENEWER
@webapp.before_request
def start_global_session():
    sg.db.session = sg.db.new_session()

@webapp.after_request
def close_global_session(response):
    sg.db.session.close()
    return response

# JWT CONFIG
@jwt.user_identity_loader
def user_identity_lookup(user):
    return user.id

@jwt.additional_claims_loader
def add_claims_to_access_token(identity):
    if isinstance(identity, User):
        return {
            'hook_type': 'USER',
            'nom': identity.troll.nom,
            'blason_uri': identity.troll.blason_uri
        }
    elif isinstance(identity, Hook):
        return {'hook_type': 'HOOK', 'sub': identity.id, 'type': identity.type}
    else:
        return { 'sub': identity.id }

def user_jwt_check(view_function):
    @wraps(view_function)
    @jwt_required()
    def wrapper(*args, **kwargs):
        jwt_data = get_jwt()
        authorized = jwt_data['hook_type'] == 'USER'
        if not authorized: raise NoAuthorizationError('Non autorisé')
        return view_function(*args, **kwargs)
    return wrapper

# EXTENSION MOUNTYHALL (web/front/public/sciz.js) : son jeton est lisible par les autres scripts du jeu,
# il n'ouvre donc que les routes /api/extension, le bestiaire, la carte et la fiche du trollarium, en lecture seule,
# les échos et les échos de chasse, que les admins écrivent aussi depuis le jeu, et la réponse à une invitation déjà reçue
# Le jeu et ses relais : seules ces adresses reçoivent le jeton (les mêmes que les @match du script)
EXTENSION_ORIGINES = ('https://games.mountyhall.com', 'https://smartphone.mountyhall.com', 'https://mhp.mh.raistlin.fr', 'https://mh2.mh.raistlin.fr')
EXTENSION_JOURS = 90

def jeton_extension(user, duree):
    return create_access_token(identity=user, expires_delta=duree, additional_claims={'hook_type': 'EXT'})

def etat_extension():
    """state signé de la connexion sans fenêtre : l'extension ne partage pas le cookie de session de SCIZ"""
    return URLSafeTimedSerializer(webapp.config['SECRET_KEY'], salt='extension')

def extension_check(view_function):
    @wraps(view_function)
    @jwt_required()
    def wrapper(*args, **kwargs):
        if get_jwt().get('hook_type') != 'EXT':
            raise NoAuthorizationError('Non autorisé')
        return view_function(*args, **kwargs)
    return wrapper

def lecture_check(view_function):
    """Utilisateur connecté, ou aperçu ouvert par l'extension (jamais « toutes les coteries », même pour l'administrateur)"""
    @wraps(view_function)
    @jwt_required()
    def wrapper(**kwargs):
        genre = get_jwt().get('hook_type')
        if genre != 'USER' and not (genre == 'EXT' and kwargs.get('coterie_id') != 0):
            raise NoAuthorizationError('Non autorisé')
        return view_function(**kwargs)
    return wrapper

def extension_coterie_check(view_function):
    @wraps(view_function)
    @extension_check
    def wrapper(coterie_id):
        coterie = sg.db.session.get(Coterie, coterie_id)
        if coterie is None or not coterie.has_partage(int(get_jwt_identity())):
            return jsonify(message='Autorisation requise'), 403
        return view_function(coterie.hook_mountyzilla)
    return wrapper

ADMIN_TROLL_ID = 104126   # créateur de SCIZ : seul à voir toutes les coteries et à se connecter comme un autre (pas sa maisonnée)

def is_admin(user_id):
    return user_id is not None and int(user_id) == ADMIN_TROLL_ID

def admin_check(view_function):
    @wraps(view_function)
    @user_jwt_check
    def wrapper(*args, **kwargs):
        if not is_admin(get_jwt_identity()):
            return jsonify(message='Réservé à l\'administrateur'), 403
        return view_function(*args, **kwargs)
    return wrapper

# ROUTES DEFINITION

# AUTHENTIFICATION
@webapp.route('/api/login')
def login():
    client = WebApplicationClient(sg.conf[sg.CONF_MH_SECTION][sg.CONF_OAUTH_CLIENT_ID])
    authorization_url = 'https://games.mountyhall.com/mountyhall/libs/oauth2/authorize.php'
    # Le retour de MountyHall arrive sur www.sciz.fr : le state doit être gardé dans la session de ce même hôte.
    # Derrière Passenger, request.host ne donne pas l'hôte public : on passe donc toujours une fois par www.sciz.fr.
    if request.args.get('w') is None:
        return redirect('https://www.sciz.fr/api/login?w=1' + ('&ext=1' if request.args.get('ext') == '1' else ''))
    session['oauth_ext'] = request.args.get('ext') == '1'
    session['oauth_state'] = secrets.token_urlsafe(32)
    url = client.prepare_request_uri(
        authorization_url,
        redirect_uri = 'https://www.sciz.fr/api/login/callback',
        scope = ['openid', 'profile'],
        state = session['oauth_state'],
        nonce = secrets.token_urlsafe(16)
    )
    return redirect(url)

# Échecs de connexion que le joueur peut régler lui-même : numéro du message sur la page d'accueil (LandingView) et texte pour l'extension
ECHECS = {'consent_required': (5, "Vous n'avez pas autorisé SCIZ sur MountyHall. Fermez cette fenêtre, recommencez et acceptez la demande."),
          'access_denied': (5, "Vous n'avez pas autorisé SCIZ sur MountyHall. Fermez cette fenêtre, recommencez et acceptez la demande."),
          'mismatching_state': (6, 'Cette demande de connexion a expiré ou a été ouverte deux fois. Fermez cette fenêtre et recommencez.')}

def page_extension(jeton, texte='La connexion à SCIZ a échoué. Fermez cette fenêtre et réessayez.'):
    """Fin de la connexion ouverte par l'extension : le jeton n'est remis qu'à une page du jeu"""
    if jeton:
        texte = 'Connexion réussie, vous pouvez fermer cette fenêtre.'
    # Le navigateur ne remet le message que si la page qui a ouvert la fenêtre est bien à cette adresse
    envoi = 'if (window.opener) { for (const o of %s) window.opener.postMessage(%s, o); window.close() }' % (json.dumps(EXTENSION_ORIGINES), json.dumps({'sciz_jeton': jeton})) if jeton else ''
    res = make_response('<!DOCTYPE html><html lang="fr"><meta charset="utf-8"><title>SCIZ</title><p>%s</p><script>%s</script></html>' % (texte, envoi))
    res.headers['Cache-Control'] = 'no-store'
    return res

@webapp.route('/api/login/callback')
def authorize():
    ext = session.pop('oauth_ext', False)
    # Connexion sans fenêtre : le jeu redirige ici la requête de l'extension, qui attend du JSON
    etat = request.args.get('state', '')
    try:
        etat_extension().loads(etat, max_age=120)
        auto = request.headers.get('Origin') in EXTENSION_ORIGINES
    except BadSignature:
        auto = False
    try:
        client = WebApplicationClient(sg.conf[sg.CONF_MH_SECTION][sg.CONF_OAUTH_CLIENT_ID])
        # Refuse un retour dont le state n'est pas celui généré pour ce navigateur (falsification de connexion)
        client.parse_request_uri_response(request.url, etat if auto else session.pop('oauth_state', None) or secrets.token_urlsafe(32))
        data = client.prepare_request_body(
            redirect_uri = 'https://www.sciz.fr/api/login/callback',
            client_secret = sg.conf[sg.CONF_MH_SECTION][sg.CONF_OAUTH_CLIENT_SECRET],
        )
        token_url = 'https://games.mountyhall.com/mountyhall/libs/oauth2/token.php'
        headers = {
            'cache-control': 'no-cache',
            'content-type': 'application/x-www-form-urlencoded',
            'accept': '*',
            'accept-encoding': 'gzip, deflate',
        }
        oResponse = requests.post(token_url, data=data, headers=headers).json()
        userinfo_url = 'https://games.mountyhall.com/mountyhall/libs/oauth2/userinfo.php'
        response = requests.get(userinfo_url, headers={**headers, 'Authorization': 'Bearer ' + oResponse['access_token']})

    except Exception as e:
        echec = ECHECS.get(getattr(e, 'error', None))
        if echec: sg.logger.info('Connexion non aboutie : %s', e.error)
        else: sg.logger.exception(e)
        if auto:
            return jsonify(message='Connexion refusée'), 400
        if ext:
            return page_extension(None, echec[1]) if echec else page_extension(None)
        return redirect('/?error=%d' % (echec[0] if echec else 2))
    # Create all the user in the maisonnee
    userinfo = response.json()
    # Jamais d'inscription à l'insu du joueur : la première fois, il clique sur « Se connecter »
    if auto and sg.db.session.get(User, int(userinfo['sub'])) is None:
        return jsonify(message='Pas encore inscrit'), 404
    ids = list(dict.fromkeys(userinfo['ids'] + [userinfo['sub']]))
    User.rattacher(ids)
    # Update the current user (celui qui vient de se connecter, pas le dernier de la liste)
    _id = int(userinfo['sub'])
    user = sg.db.session.get(User, _id)
    user.troll.nom = html.unescape(str(userinfo['nom']))   # « &#337; » : accents rares, comme dans mh_caller
    user.troll.niv = userinfo['niveau']
    user.troll.race = userinfo['race']
    if userinfo['blason'].startswith('/MH_Blasons/'):
    	userinfo['blason'] = 'https://games.mountyhall.com/' + userinfo['blason']
    user.troll.blason_uri = userinfo['blason'].split('?')[0]
    user.troll.guilde_id = userinfo['guilde']['id'] if userinfo['guilde'] is not None else None
    user = sg.db.upsert(user)
    if auto:
        return jsonify(jeton=jeton_extension(user, datetime.timedelta(days=EXTENSION_JOURS))), 200
    if ext:
        return page_extension(jeton_extension(user, datetime.timedelta(days=EXTENSION_JOURS)))
    jwt = create_access_token(identity=user, expires_delta=datetime.timedelta(minutes=user.web_session_duration))
    res = make_response(render_template('index.html'))
    res.set_cookie('sciz_session', jwt, secure=True)
    return res, 200

@webapp.route('/api/login_as/<int:troll_id>', endpoint='login_as', methods=('GET','POST',))
@user_jwt_check
def login_as(troll_id):
    maisonnee_id = sg.db.session.query(Troll.maisonnee_id).filter(Troll.id == get_jwt_identity()).scalar()
    if maisonnee_id is None:
        return jsonify(message='Autorisation requise'), 401
    if sg.db.session.query(Troll).filter(and_(Troll.id == troll_id, Troll.maisonnee_id == maisonnee_id)).count() < 1:
        return jsonify(message='Autorisation requise'), 401
    user = sg.db.session.get(User, troll_id)
    # Pendant une impersonation, le retour au compte admin reste possible
    by = get_jwt().get('impersonated_by')
    jwt = create_access_token(identity=user, expires_delta=datetime.timedelta(minutes=IMPERSONATION_MINUTES if by else user.web_session_duration),
                              additional_claims={'impersonated_by': by} if by else None)
    res = make_response()
    res.set_cookie('sciz_session', jwt, secure=True)
    return res, 200

# IMPERSONATION (admin SCIZ seulement) : se connecter comme un autre utilisateur pour le déboguer
IMPERSONATION_MINUTES = 60

@webapp.route('/api/admin/users', endpoint='admin_users', methods=('GET',))
@admin_check
def admin_users():
    q = (request.args.get('q') or '').strip()
    query = sg.db.session.query(Troll.id, Troll.nom).join(User, User.id == Troll.id)
    if q.isdigit():
        query = query.filter(Troll.id == int(q))
    elif q:
        query = query.filter(unaccent(Troll.nom).ilike('%' + q + '%'))
    return jsonify(users=[{'id': i, 'nom': n} for i, n in query.order_by(func.lower(Troll.nom)).limit(20)]), 200

@webapp.route('/api/admin/impersonate/<int:troll_id>', endpoint='impersonate', methods=('POST',))
@admin_check
def impersonate(troll_id):
    user = sg.db.session.get(User, troll_id)
    if user is None:
        return jsonify(message='Utilisateur inconnu'), 404
    admin_id = get_jwt().get('impersonated_by') or get_jwt_identity()
    sg.logger.warning('Impersonation : %s se connecte comme %s (%s)' % (admin_id, user.id, user.troll.nom))
    jwt = create_access_token(identity=user, expires_delta=datetime.timedelta(minutes=IMPERSONATION_MINUTES),
                              additional_claims={'impersonated_by': admin_id})
    res = make_response()
    res.set_cookie('sciz_session', jwt, secure=True)
    return res, 200

@webapp.route('/api/impersonate/stop', endpoint='impersonate_stop', methods=('POST',))
@user_jwt_check
def impersonate_stop():
    by = get_jwt().get('impersonated_by')
    admin = sg.db.session.get(User, by) if by is not None and is_admin(by) else None
    if admin is None:
        return jsonify(message='Autorisation requise'), 403
    sg.logger.warning('Impersonation : %s revient à son compte' % admin.id)
    jwt = create_access_token(identity=admin, expires_delta=datetime.timedelta(minutes=admin.web_session_duration))
    res = make_response()
    res.set_cookie('sciz_session', jwt, secure=True)
    return res, 200

# MOBS
@webapp.route('/api/mobs', endpoint='get_mobs_list', methods=('POST',))
@user_jwt_check
def get_mobs_list():
    data = request.get_json()
    if 'search' not in data:
        return jsonify(message='Une erreur est survenue...'), 400
    # Chaque mot doit apparaître dans le nom ou l'âge (« Gobelin Magique », « gobelin jeune »)
    words = [w for w in (sg.flatten(p) for p in re.split(r'\W+', data.get('search') or '')) if w]
    if not words:
        return jsonify([]), 200
    # Une ligne par (nom, âge), en ne lisant que event_cdm : charger les CdM complètes
    # avec leur événement prenait 15 à 40 s quand elles n'étaient pas en cache
    query = sg.db.session.query(cdmEvent.mob_nom, cdmEvent.mob_age, func.min(cdmEvent.mob_id))
    for w in words:
        query = query.filter(or_(unaccent(cdmEvent.mob_nom).ilike('%' + w + '%'), unaccent(cdmEvent.mob_age).ilike('%' + w + '%')))
    rows = query.group_by(cdmEvent.mob_nom, cdmEvent.mob_age).order_by(cdmEvent.mob_nom, cdmEvent.mob_age).all()
    # Blasons en une seule requête
    mob_ids = {r[2] for r in rows if r[2] is not None}
    blasons = dict(sg.db.session.query(Mob.id, MetaMob.blason_uri).join(MetaMob, Mob.metamob_id == MetaMob.id).filter(Mob.id.in_(mob_ids)).all()) if mob_ids else {}
    return jsonify([{'nom': nom + ' [' + age + ']', 'blason_uri': blasons.get(mob_id)} for nom, age, mob_id in rows]), 200

@webapp.route('/api/nbCDM', endpoint='get_nb_cdm', methods=('GET',))
@user_jwt_check
def get_nb_cdm():
    res = jsonify(sg.db.session.query(cdmEvent).count())
    return res, 200

# USER PROFIL
@webapp.route('/api/users/<int:id>', endpoint='get_users_list', methods=('GET',))
@user_jwt_check
def get_users_list(id):
    coterie = sg.db.session.get(Coterie, id)
    # Inscrits hors de la coterie : une requête (le trõll de chaque inscrit est joint, pas chargé un par un)
    exclus = {p.user_id for p in coterie.partages_actifs} | {get_jwt_identity()}
    rows = sg.db.session.query(User.id, Troll.nom, Troll.blason_uri).outerjoin(Troll, Troll.id == User.id).all()
    return jsonify([{'id': i, 'nom': nom, 'blason_uri': blason} for i, nom, blason in rows if i not in exclus]), 200

@webapp.route('/api/profil', endpoint='get_profil', methods=('GET',))
@user_jwt_check
def get_profil():
    user = sg.db.session.get(User, get_jwt_identity())
    res = jsonify(sciz_mail=user.mail, user_mail=user.user_mail,
                  session=user.web_session_duration // 60, pwd_mh=user.mh_api_key,
                  max_sp_dyn=user.appels_par_jour, desactive=user.mh_sp_avant_desactivation is not None, max_sp_sta=user.max_mh_sp_static,
                  count_sp_dyn=user.nb_calls_today('Dynamique'), count_sp_sta=mh_statiques.compte(user.id))
    return res, 200

@webapp.route('/api/maisonnee', endpoint='get_maisonnee', methods=('GET',))
@user_jwt_check
def get_maisonnee():
    user = sg.db.session.get(User, get_jwt_identity())
    maisonnee = sg.db.session.query(Troll).filter(and_(Troll.maisonnee_id == user.troll.maisonnee_id, Troll.id != user.id)).all()
    trolls = []
    for troll in maisonnee:
        trolls.append({'id': troll.id, 'nom': troll.nom, 'blason_uri': troll.blason_uri})
    return jsonify({'maisonnee': trolls}), 200


@webapp.route('/api/profil', endpoint='set_profil', methods=('POST',))
@user_jwt_check
def set_profil():
    data = request.get_json()
    user = sg.db.session.get(User, get_jwt_identity())
    if user.update(**data) is None:
        return jsonify(message='Une erreur est survenue...'), 400
    return jsonify(message='Profil sauvegardé !', max_sp_dyn=user.appels_par_jour, max_sp_sta=user.max_mh_sp_static or 0), 200

@webapp.route('/api/profil', endpoint='delete_profil', methods=('DELETE',))
@user_jwt_check
def delete_profil():
    user = sg.db.session.get(User, get_jwt_identity())
    # If the only admin of a group delete its account then everybody becomes admin
    # If there is nobody with an active share, then the group is deleted
    for partage in user.partages:
        if len(partage.coterie.partages_actifs) < 1:
            sg.db.delete(partage.coterie)
        if partage.coterie.has_partage(user.id, True) and len(partage.coterie.partages_admins) <= 1:
            for partage_user in partage.coterie.partages_utilisateurs:
                partage_user.admin = True
                sg.db.upsert(partage_user)
    sg.db.delete(user)
    return jsonify(message='Profil supprimé !'), 200

@webapp.route('/api/calls/<int:page>', endpoint='get_mh_calls', methods=('GET',))
@user_jwt_check
def get_mh_calls(page):
    total_calls = sg.db.session.query(MhCall).filter(MhCall.user_id == get_jwt_identity()).count()
    calls = sg.db.session.query(MhCall).filter(MhCall.user_id == get_jwt_identity()).order_by(MhCall.time.desc()).offset(min(total_calls, 10 * (page - 1))).limit(10).all()
    purges = sg.db.session.query(User.nb_mh_calls_purges).filter(User.id == get_jwt_identity()).scalar() or 0
    noms = {i: n for i, n in sg.db.session.query(Troll.id, Troll.nom).filter(Troll.id.in_({c.par_id for c in calls if c.par_id}))}
    return jsonify(total=total_calls, depuis_toujours=total_calls + purges, jours=stats.JOURS_APPELS,
                   calls=[dict(sg.row2dict(c), par_nom=noms.get(c.par_id)) for c in calls]), 200

# GROUPS
@webapp.route('/api/groups/<path:path>', endpoint='get_coteries', methods=('GET',))
@webapp.route('/api/groups', endpoint='get_coteries', defaults={'path': ''}, methods=('GET',))
@user_jwt_check
def get_coteries(path):
    user = sg.db.session.get(User, get_jwt_identity())
    # Shares
    partage_perso = user.partage_perso
    partages_actifs = user.partages_actifs
    partages_invitations = user.partages_invitations if 'withinvites' in path else []
    # Groups
    coterie_perso = sg.row2dict(partage_perso.coterie)
    coteries = [sg.row2dict(p.coterie) for p in partages_actifs]
    invitations = [sg.row2dict(p.coterie) for p in partages_invitations]
    # Add MP/PX link and hooks if admin ans asked for
    for p, c in zip([partage_perso] + partages_actifs + partages_invitations, [coterie_perso] + coteries + invitations):
        c['mp_link'] = p.coterie.mp_link
        c['px_link'] = p.coterie.px_link
        if 'withhooks' in path:
            c['hooks'] = [sg.row2dict(h) for h in p.coterie.hooks]
    # Result
    return jsonify(coterie_perso=coterie_perso, coteries=coteries, invitations=invitations, admin=is_admin(user.id)), 200

@webapp.route('/api/group/<int:id>', endpoint='get_coterie', methods=('GET',))
@user_jwt_check
def get_coterie(id):
    coterie = sg.db.session.get(Coterie, id)
    c = sg.row2dict(coterie)
    c['px_link'] = coterie.px_link
    c['mp_link'] = coterie.mp_link
    if coterie.has_partage(get_jwt_identity(), False):
        return jsonify(coterie=c), 200
    return jsonify(message='Autorisation requise'), 401

@webapp.route('/api/group/<int:id>', endpoint='set_coterie', methods=('POST',))
@user_jwt_check
def set_coterie(id):
    data = request.get_json()
    coterie = sg.db.session.get(Coterie, id)
    try:
        coterie.update(get_jwt_identity(), **data) # Admin check is done in routine
    except ValueError as e:
        sg.db.session.rollback()
        return jsonify(message=str(e)), 400
    return jsonify(message='Coterie mise à jour'), 200

@webapp.route('/api/group/<int:id>', endpoint='delete_coterie', methods=('DELETE',))
@user_jwt_check
def delete_coterie(id):
    coterie = sg.db.session.get(Coterie, id)
    if coterie.has_partage(get_jwt_identity(), True):
        sg.db.delete(coterie)
        return jsonify(message='Coterie supprimée !'), 200
    return jsonify(message='Autorisation requise'), 401

@webapp.route('/api/share/invite/<int:id>', endpoint='accept_or_refuse_invite', methods=('DELETE', 'POST'))
@user_jwt_check
def accept_or_refuse_invite(id):
    return repond_invitation(id, request.get_json(silent=True) or {}, request.method == 'POST')  # DELETE (refuse) has no body

def repond_invitation(id, data, accepte):
    coterie = sg.db.session.get(Coterie, id)
    if coterie is not None and coterie.has_pending_partage(int(get_jwt_identity())):
        now = datetime.datetime.now()
        # Seulement celles encore en attente : une ligne plus récente peut avoir été annulée. En double, une seule suffit
        partage, *doubles = [p for p in coterie.partages_invitations if p.user_id == int(get_jwt_identity())]
        for p in doubles:
            p.end = now
        if accepte:
            partage.pending = False
            partage.start = now
            partage.sharingEvents = data['sharingEvents']
            partage.sharingProfile = data['sharingProfile']
            partage.sharingView = data['sharingView']
            partage.sharingInventaire = data.get('sharingInventaire', True)
            partage.sharingInventaireGuilde = data.get('sharingInventaireGuilde', True)
            message = 'Invitation acceptée'
        else:
            partage.end = now
            message = 'Invitation déclinée'
        sg.db.upsert(partage)
        return jsonify(message=message), 200
    return jsonify(message='Autorisation requise'), 401

@webapp.route('/api/group/create', endpoint='create_coterie', methods=('POST',))
@user_jwt_check
def create_coterie():
    data = request.get_json()
    try:
        Coterie.create(get_jwt_identity(), data.get('nom'), data.get('blason_uri'), data.get('desc'))
    except ValueError as e:
        return jsonify(message=str(e)), 400
    return jsonify(message='Coterie créée'), 200

@webapp.route('/api/shares/<int:id>', endpoint='get_partages', methods=('GET',))
@user_jwt_check
def get_partages(id):
    coterie = sg.db.session.get(Coterie, id)
    me = get_jwt_identity()
    if coterie.has_partage(me) or coterie.has_pending_partage(me):
        def item(p):
            d = sg.row2dict(p)
            if p.user_id != me:
                d.pop('filtres', None)   # les mots masqués d'un membre ne regardent que lui
            out = {'partage': d, 'nom': p.user.nom, 'blason_uri': p.user.blason_uri}
            if appels is not None:
                out['appels'] = {**appels.get(p.user_id, {}), 'limite': p.user.appels_par_jour, 'limite_sta': p.user.max_mh_sp_static or 0, 'cle': bool(p.user.mh_api_key)}
            return out
        # Admins : appels MountyHall de chaque membre, pour les rafraîchir à sa place
        appels = None
        if coterie.has_partage(me, True):
            ids = [p.user_id for p in coterie.partages_actifs]
            appels = {u: {'profil4': p4, 'vue2': v2, 'dyn24': n, 'stocks': st, 'sta24': ns} for u, p4, v2, n, st, ns in sg.db.session.execute(text(
                "select user_id, max(time) filter (where nom = 'Profil4' and status = 0), max(time) filter (where nom = 'Vue2' and status = 0), "
                "count(*) filter (where type = 'Dynamique' and status = 0 and time > now() - interval '24 hours'), "
                "max(time) filter (where type = 'Statique' and status = 0), count(*) filter (where type = 'Statique' and time > now() - interval '24 hours') "
                "from sciz.user_mh_call where user_id = any(:u) and time > now() - interval '30 days' group by 1"), {'u': ids})}
        return jsonify(admins=[item(p) for p in coterie.partages_admins],
                       users=[item(p) for p in coterie.partages_utilisateurs],
                       pending=[item(p) for p in coterie.partages_invitations]), 200
    return jsonify(message='Autorisation requise'), 401

@webapp.route('/api/shares/<int:id>', endpoint='delete_partage', methods=('DELETE',))
@user_jwt_check
def delete_partage(id):
    coterie = sg.db.session.get(Coterie, id)
    if coterie.has_partage(get_jwt_identity(), False) and not (coterie.has_partage(get_jwt_identity(), True) and len(coterie.partages_admins) <= 1):
        now = datetime.datetime.now()
        partage = next(p for p in coterie.partages_actifs if p.user_id == get_jwt_identity())   # la plus récente peut être une invitation annulée
        partage.end = now
        sg.db.upsert(partage)
        return jsonify(message='Partage supprimé'), 200
    return jsonify(message='Partage non supprimé'), 400

def coterie_lisible(coterie_id):
    """La coterie si l'utilisateur connecté en est membre, sinon None. 0 : toutes les coteries, pour l'administrateur seul"""
    if coterie_id == 0:
        return ToutesCoteries() if is_admin(get_jwt_identity()) else None
    coterie = sg.db.session.get(Coterie, coterie_id)
    return coterie if coterie is not None and coterie.has_partage(get_jwt_identity(), False) else None

# EVENTS
EVENT_TYPES_FILTERABLE = ('Combat', 'Connaissance des Monstres', 'Analyse Anatomique', 'Trésor', 'Champignon',
                          'Téléportation', 'Construire un Piège', 'Suivant', 'Utilisateur', 'Déplacement')

@webapp.route('/api/events/<int:coterie_id>/<int:limit>/<int:offset>/<int:last_time>', endpoint='get_user_events', methods=('GET',))
@webapp.route('/api/events/<int:coterie_id>/<int:limit>/<int:offset>/<int:last_time>/revert', endpoint='get_user_events', methods=('GET',))
@user_jwt_check
def get_user_events(coterie_id, limit, offset, last_time):
    coterie, viewer_id = coterie_lisible(coterie_id), get_jwt_identity()
    if coterie_id == 0 and coterie is not None and request.args.get('coterie', type=int):   # ?coterie= : l'administrateur en regarde une seule
        coterie, viewer_id = sg.db.session.get(Coterie, request.args.get('coterie', type=int)), None
    if coterie is not None:
        # Optional filter on event types: ?types=Combat,Analyse Anatomique
        types = [t for t in request.args.get('types', '').split(',') if t in EVENT_TYPES_FILTERABLE] or None
        return jsonify(events=coterie.get_events(min(limit, 100), offset, abs(last_time), 'revert' in request.url_rule.rule, types, viewer_id, request.args.get('numero', type=int))), 200
    return jsonify(message='Autorisation requise'), 401

# CARTE
def compresse(data):
    """Réponse JSON compressée : la carte pèse plusieurs centaines de Ko"""
    r = jsonify(data)
    if 'gzip' in request.headers.get('Accept-Encoding', ''):
        r.set_data(gzip.compress(r.get_data(), 5))
        r.headers['Content-Encoding'], r.headers['Vary'] = 'gzip', 'Accept-Encoding'
    return r, 200

@webapp.route('/api/carte/lieux', endpoint='get_carte_lieux', methods=('GET',))
@lecture_check
def get_carte_lieux():
    return compresse(carte.lieux())

@webapp.route('/api/carte/stations', endpoint='get_carte_stations', methods=('GET',))
@lecture_check
def get_carte_stations():
    return compresse(carte.stations())

@webapp.route('/api/carte/communautaire', endpoint='get_carte_communautaire', methods=('GET',))
@webapp.route('/api/carte/communautaire/<string:genre>/<int:id>', endpoint='get_carte_communautaire', methods=('GET',))
@user_jwt_check
def get_carte_communautaire(genre=None, id=None):
    """Lieux et monstres, sans aucune donnée de coterie : pour tout inscrit"""
    if genre is not None:
        fiche = carte.fiche_communautaire(genre, id)
        return (jsonify(fiche), 200) if fiche else (jsonify(message='Rien de plus n\'est connu de tous.'), 404)
    jours = request.args.get('jours', 7, type=int)
    return compresse(carte.communautaire(get_jwt_identity(), jours if jours in carte.JOURS else 7))

@webapp.route('/api/carte/<int:coterie_id>', endpoint='get_carte', methods=('GET',))
@webapp.route('/api/carte/<int:coterie_id>/<string:genre>/<int(signed=True):id>', endpoint='get_carte', methods=('GET',))
@lecture_check
def get_carte(coterie_id, genre=None, id=None):
    """Carte de la coterie (?jours=1|7|30), ou fiche d'un de ses éléments"""
    coterie = coterie_lisible(coterie_id)
    if coterie is None:
        return jsonify(message='Autorisation requise'), 401
    if genre is not None:
        fiche = carte.fiche(coterie, genre, id)
        if fiche:
            fiche['vu'] = carte.vu_par(coterie, genre, id, get_jwt_identity())
        return (jsonify(fiche), 200) if fiche else (jsonify(message='La coterie ne sait rien de plus.'), 404)
    jours = request.args.get('jours', 7, type=int)
    # ?pres=rayon&x=&y= : les alentours seulement, pour un premier affichage rapide
    r = request.args.get('pres', type=int)
    pres = r and (request.args.get('x', type=int), request.args.get('y', type=int), max(5, min(100, r)))
    return compresse(carte.carte(coterie, get_jwt_identity(), jours if jours in carte.JOURS else 7, pres or None))

@webapp.route('/api/diplomatie/<int:coterie_id>', endpoint='set_diplomatie', methods=('POST',))
@webapp.route('/api/diplomatie/<int:coterie_id>/<int:id>', endpoint='set_diplomatie', methods=('DELETE',))
@webapp.route('/api/diplomatie/<int:coterie_id>/lot', endpoint='set_diplomatie', methods=('POST',), defaults={'lot': True})
@user_jwt_check
def set_diplomatie(coterie_id, id=None, lot=False):
    """Ajoute, remplace ou retire une ligne, ou plusieurs (lot) (admins de la coterie) ; renvoie la liste à jour"""
    coterie = sg.db.session.get(Coterie, coterie_id)
    if coterie is None or not coterie.has_partage(get_jwt_identity(), True):
        return jsonify(message='Réservé aux administrateurs de la coterie'), 401
    if id is not None:
        diplomatie.retire(coterie_id, id)
    else:
        try:
            (diplomatie.lot if lot else diplomatie.note)(coterie_id, get_jwt_identity(), request.get_json())
        except ValueError as e:
            sg.db.session.rollback()
            return jsonify(message=str(e)), 400
    return jsonify(diplomatie.liste(coterie_id)), 200

@webapp.route('/api/diplomatie/<int:coterie_id>/statuts', endpoint='set_diplomatie_statuts', methods=('POST',))
@user_jwt_check
def set_diplomatie_statuts(coterie_id):
    """Catégories de la diplomatie : ajouter, renommer, recolorer, ordonner, retirer (admins de la coterie)"""
    coterie = sg.db.session.get(Coterie, coterie_id)
    if coterie is None or not coterie.has_partage(get_jwt_identity(), True):
        return jsonify(message='Réservé aux administrateurs de la coterie'), 401
    try:
        return jsonify(diplomatie.regle_statuts(coterie_id, request.get_json())), 200
    except ValueError as e:
        sg.db.session.rollback()
        return jsonify(message=str(e)), 400

@webapp.route('/api/diplomatie/cherche', endpoint='search_diplomatie', methods=('GET',))
@user_jwt_check
def search_diplomatie():
    # Monstres : seulement ceux que connaît une coterie dont on est membre
    coterie = sg.db.session.get(Coterie, request.args.get('coterie', 0, type=int))
    coterie = coterie if coterie is not None and coterie.has_partage(get_jwt_identity()) else None
    return jsonify(diplomatie.cherche(request.args.get('genre'), request.args.get('q'), coterie)), 200

# STATISTIQUES
@webapp.route('/api/stats', endpoint='get_stats', methods=('GET',))
@webapp.route('/api/mes-stats', endpoint='get_stats', methods=('GET',))
@webapp.route('/api/stats/coterie/<int:coterie>', endpoint='get_stats', methods=('GET',))
@user_jwt_check
def get_stats(coterie=None):
    """Statistiques d'une période (?gran=jour|semaine|mois|annee&debut=AAAA-MM-JJ), comparée à la précédente à durée égale,
    ou depuis le début (?gran=tout) :
    tous les trõlls (?type=<sciz_type>, répétable, restreint les événements), celui qui est connecté, ou les membres d'une de ses coteries."""
    gran, s = request.args.get('gran', 'mois'), sg.db.session
    if gran not in stats.MOYENNES:
        return jsonify(message='Période inconnue'), 400
    try:
        debut = datetime.date.fromisoformat(request.args.get('debut') or datetime.date.today().replace(day=1).isoformat())
    except ValueError:
        return jsonify(message='Date invalide'), 400
    if not datetime.date(2000, 1, 1) <= debut <= datetime.date.today():
        return jsonify(message='Date hors de l\'historique'), 400
    if coterie is not None:
        c = s.get(Coterie, coterie)
        if c is None or not c.has_partage(get_jwt_identity()):
            return jsonify(message='Autorisation requise'), 401
        events, starts = troll_lookup.coterie_sharers(c)[1], troll_lookup.share_starts(c)
        return jsonify(stats.coterie(s, gran, debut, {i: starts[i] for i in events})), 200
    if request.path == '/api/mes-stats':
        return jsonify(stats.page(s, gran, debut, troll=int(get_jwt_identity()))), 200
    stats.fill_days(s)
    res = stats.page(s, gran, debut, request.args.getlist('type'))
    hooks = {t: n for t, n in s.execute(text("select type, count(*) from sciz.hook where jwt is not null "
                                             "and (type <> 'Discord' or channel_id is not null) group by 1"))}
    return jsonify(
        **res,
        maisonnees=s.execute(text('select count(distinct t.maisonnee_id) from sciz.user u join sciz.being_troll t on t.id = u.id')).scalar(),
        coteries=s.execute(text('select count(*) from sciz.coterie where grouped')).scalar(),
        integrations=[{'type': t, 'branchees': hooks.get(t, 0)} for t in ('Discord', 'Miaou')],
    ), 200

@webapp.route('/api/stats/trolls', endpoint='get_stats_trolls', methods=('GET',))
@user_jwt_check
def get_stats_trolls():
    return jsonify(stats.trolls(sg.db.session)), 200

# ADMINISTRATION (créateur seulement)
@webapp.route('/api/admin/coteries', endpoint='admin_coteries', methods=('GET',))
@admin_check
def admin_coteries():
    rows = sg.db.session.execute(text('select id, nom from sciz.coterie where grouped order by lower(nom)')).fetchall()
    return jsonify(coteries=[{'id': r[0], 'nom': r[1]} for r in rows]), 200

@webapp.route('/api/events/<int:event_id>', endpoint='delete_user_event', methods=('DELETE',))
@user_jwt_check
def delete_user_event(event_id):
    event = sg.db.new_session().get(Event, event_id)
    user = sg.db.session.get(User, get_jwt_identity())
    if event is not None and user is not None and event.owner_id == user.id:
        events = [event]
        if getattr(event, 'cibles', None) or getattr(event, 'effets_bulle', None) or getattr(event, 'freres', None):   # affichés en un seul : supprimés ensemble
            events = sg.db.session.query(Event).filter(Event.owner_id == event.owner_id, Event.time == event.time, Event.mail_body == event.mail_body).order_by(Event.id.desc()).all()
        elif getattr(event, 'autre_mail', None) is not None:   # potion prise sur soi : deux mails, un seul affiché
            events = [event, event.autre_mail]
        for event in events:
            for p in user.partages:
                for h in p.coterie.hooks:
                    if h.last_event_id == event.id:
                        h.last_event_id = sg.db.session.query(Event.id).filter(Event.id < h.last_event_id).order_by(Event.id.desc()).limit(1).scalar()
                        sg.db.upsert(h)
        for event in events:
            sg.db.delete(event)
        return jsonify(message='Événement supprimé !'), 200
    return jsonify(message='Autorisation requise'), 401

# HOOKS
@webapp.route('/api/hook/renew/<int:id>', endpoint='renew', methods=('POST',))
@user_jwt_check
def renew(id):
    hook = sg.db.session.get(Hook, id)
    if hook is None:
        return jsonify(message='Intégration introuvable'), 404
    if hook.coterie.has_partage(get_jwt_identity(), True) or hook.jwt is None:
        hook.jwt = create_access_token(identity=hook, expires_delta=False)
        sg.db.upsert(hook)
        return jsonify(message='Hook renouvelé'), 200
    return jsonify(message='Autorisation requise'), 401

# Commandes « !!sciz » de Miaou : l'adresse et la forme de la réponse sont celles du plugin installé chez eux
def hook_miaou():
    jeton = request.headers.get('Authorization')
    hook = sg.db.session.query(Hook).filter(Hook.jwt == jeton, Hook.type == 'Miaou').first() if jeton else None
    return hook if hook is not None and hook.coterie is not None else None

@webapp.route('/api/hook/request', endpoint='commande_miaou', methods=('POST',))
def commande_miaou():
    hook = hook_miaou()
    if hook is None:
        return jsonify(message='Autorisation requise'), 401
    from modules import miaou   # au premier appel seulement : charge discord.py (14 Mo)
    try:
        data = request.get_json(silent=True) or {}
        demande = str(data.get('req') or '')[:200]
        if data.get('cle') and sg.flatten(demande).split()[:1] == ['echos']:   # les anciens plugins n'envoient pas de clé
            reponse = miaou.echos_du_troll(hook, int(data.get('troll') or 0), str(data['cle']))
        else:
            reponse = miaou.repond(hook, demande)
    except Exception:
        sg.db.session.rollback()
        sg.logger.exception('Commande Miaou en échec')
        reponse = 'Erreur de SCIZ sur cette commande.'
    return jsonify(message=[] if reponse is None else [reponse]), 200

@webapp.route('/api/hook/noms', endpoint='noms_miaou', methods=('POST',))
def noms_miaou():
    hook = hook_miaou()
    if hook is None:
        return jsonify(message='Autorisation requise'), 401
    from modules import miaou
    data = request.get_json(silent=True) or {}
    return jsonify(noms=miaou.noms(hook, str(data.get('commande')), str(data.get('texte') or '')[:60].strip())), 200

# NOTIFICATIONS DESKTOP (intégration personnelle : voir modules/desktop.py)
@webapp.route('/api/desktop/etat', endpoint='etat_desktop', methods=('POST',))
@user_jwt_check
def etat_desktop():
    return jsonify(desktop.etat(get_jwt_identity(), (request.get_json() or {}).get('endpoint'))), 200

@webapp.route('/api/desktop', endpoint='regler_desktop', methods=('POST',))
@user_jwt_check
def regler_desktop():
    if get_jwt().get('impersonated_by'):
        return jsonify(message='Indisponible en étant connecté comme un autre trõll'), 403
    data = request.get_json() or {}
    try:
        return jsonify(desktop.regler(get_jwt_identity(), data.get('endpoint'), data.get('p256dh'), data.get('auth'), data.get('coteries') or [], [int(c) for c in data.get('alertes') or []])), 200
    except ValueError as e:
        return jsonify(message=str(e)), 400

@webapp.route('/api/desktop/test', endpoint='tester_desktop', methods=('POST',))
@user_jwt_check
def tester_desktop():
    if get_jwt().get('impersonated_by'):
        return jsonify(message='Indisponible en étant connecté comme un autre trõll'), 403
    try:
        desktop.tester(get_jwt_identity(), (request.get_json() or {}).get('endpoint'))
    except ValueError as e:
        return jsonify(message=str(e)), 400
    return jsonify(message='Notification envoyée'), 200

@webapp.route('/api/desktop/oublier', endpoint='oublier_desktop', methods=('POST',))
@user_jwt_check
def oublier_desktop():
    desktop.oublier((request.get_json() or {}).get('endpoint'))
    return jsonify(message='Notifications desktop arrêtées sur ce navigateur'), 200

# Le navigateur n'accepte ce script que servi à la racine du site
@webapp.route('/sw.js')
def service_worker():
    res = make_response(webapp.send_static_file('sw.js'))
    res.headers['Cache-Control'] = 'no-cache'
    return res

# Adresse stable de l'extension : c'est elle que le jeu charge
@webapp.route('/sciz.js')
@webapp.route('/sciz.dev.js')   # version de travail
def script_extension():
    res = make_response(webapp.send_static_file(request.path[1:]))
    res.headers['Cache-Control'] = 'no-cache'
    return res

@webapp.route('/api/extension/connexion', methods=('GET',))
def extension_connexion():
    """Paramètres de la demande d'accès que l'extension fait elle-même à MountyHall, depuis la page du jeu"""
    url = WebApplicationClient(sg.conf[sg.CONF_MH_SECTION][sg.CONF_OAUTH_CLIENT_ID]).prepare_request_uri(
        'https://games.mountyhall.com/',
        redirect_uri = 'https://www.sciz.fr/api/login/callback',
        scope = ['openid', 'profile'],
        state = etat_extension().dumps(secrets.token_urlsafe(16)),
        nonce = secrets.token_urlsafe(16)
    )
    return jsonify(parametres=url.split('?', 1)[1]), 200

@webapp.route('/api/extension/moi', endpoint='extension_moi', methods=('GET',))
@extension_check
def extension_moi():
    user = sg.db.session.get(User, int(get_jwt_identity()))
    if user is None:
        return jsonify(message='Autorisation requise'), 401
    coteries = sorted((p.coterie for p in user.partages_actifs), key=lambda c: (c.nom or '').lower()) + [p.coterie for p in user.partages if not p.coterie.grouped]
    titres = echos.titres(user.id, [c for c in coteries if c.grouped])
    admin = {p.coterie_id for p in user.partages_actifs if p.admin}
    chasse = proies.paires(user.id, [c for c in coteries if c.grouped], admin)
    invitations = [{'id': p.coterie_id, 'nom': p.coterie.nom, 'desc': p.coterie.desc} for p in user.partages_invitations]
    return jsonify(id=user.id, nom=user.troll.nom, invitations=invitations, coteries=[{'id': c.id, 'nom': c.nom, 'echos': sum(t['neuf'] for t in titres[c.id]) if c.id in titres else None, 'titres': titres.get(c.id), 'proies': chasse.get(c.id), 'admin': c.id in admin} for c in coteries]), 200

@webapp.route('/api/extension/troll/<int:troll_id>', endpoint='extension_troll', methods=('POST',))
@extension_check
def extension_troll(troll_id):
    """Jeton d'un autre trõll de la même maisonnée, sans repasser par MountyHall ; il expire en même temps"""
    maisonnee_id = sg.db.session.query(Troll.maisonnee_id).filter(Troll.id == int(get_jwt_identity())).scalar()
    user = sg.db.session.get(User, troll_id)
    if user is None or maisonnee_id is None or user.troll.maisonnee_id != maisonnee_id:
        return jsonify(message='Autorisation requise'), 403
    return jsonify(jeton=jeton_extension(user, datetime.datetime.fromtimestamp(get_jwt()['exp']) - datetime.datetime.now())), 200

PARTAGES = ('sharingEvents', 'sharingProfile', 'sharingView', 'sharingInventaire', 'sharingInventaireGuilde')

@webapp.route('/api/extension/invitation/<int:id>', endpoint='extension_invitation', methods=('POST',))
@extension_check
def extension_invitation(id):
    data = request.get_json(silent=True) or {}
    if not isinstance(data.get('accepte'), bool):
        return jsonify(message='Réponse attendue'), 400
    return repond_invitation(id, {k: data.get(k) is True for k in PARTAGES}, data['accepte'])   # rien n'est partagé sans être coché

@webapp.route('/api/extension/<int:coterie_id>/vue', endpoint='extension_vue', methods=('POST',))
@extension_coterie_check
def extension_vue(hook):
    """Tout ce que la coterie sait de la vue affichée, en un appel. Chaque clé demandée est rendue."""
    data = request.get_json() or {}
    try:
        ids = {k: [int(i) for i in data[k]][:1000] for k in ('tresors', 'champignons', 'portails', 'trolls', 'suivants', 'flous') if k in data}
        pieges, zone = ([int(data[c][k]) for k in ('x', 'y', 'n', 'h', 'v')] if c in data else None for c in ('pieges', 'zone'))
        monstres = [{'name': str(m[0]), 'age': str(m[1])} for m in data.get('monstres') or []][:2000]
    except (TypeError, ValueError, KeyError, IndexError):
        return jsonify(message='Une erreur est survenue...'), 400
    res = {}
    if 'tresors' in ids: res['tresors'] = hook.get_treasures_for(ids['tresors'], 1000)
    if 'champignons' in ids: res['champignons'] = hook.get_mushrooms_for(ids['champignons'], 1000)
    if 'portails' in ids:
        res['portails'] = hook.get_portals_for(ids['portails'], 1000)
        res['sorties'] = [{k: p[k] for k in ('x', 'y', 'n', 'xd', 'yd', 'nd', 'creation', 'createur', 'sortie')} for p in carte.portails(hook.coterie) if p['sur']]
    if pieges: res['pieges'], res['pieges_vus'] = hook.get_traps_for(*pieges), carte.pieges_vus(hook.coterie, *pieges)
    if 'trolls' in ids:
        res['trolls'] = hook.get_trolls_for()
        now = datetime.datetime.now()
        recents = {r['id']: r for r in troll_lookup.coterie_status(hook.coterie, now)[0] if troll_lookup.recente(r, now)}
        for t in res['trolls']:
            r = recents.get(t['id'])
            d = r and troll_lookup.menace(r)
            t['pv_a_venir'] = r and (troll_lookup.pv_a_venir(r) or '').replace('**', '') or None
            t['pv_bas'] = None if not d or d['plein'] or d['bas'] is None else max(d['bas'], 0)   # en danger, comme dans /sciz pv
        res['membres'] = [p.user_id for p in hook.coterie.partages_actifs or []]   # même ceux qui ne partagent rien
        # Hors coterie : ceux dont le Trollarium a quelque chose à dire
        autres = set(ids['trolls']) - {t['id'] for t in res['trolls']}
        res['connus'] = sorted(troll_lookup.combattus(autres, troll_lookup.coterie_sharers(hook.coterie)[1]))
    if 'flous' in ids:   # « Créature Floue » dans le jeu : le vrai nom, si quelqu'un a vu ce monstre de plus près
        res['noms'] = mob_lookup.vrais_noms(ids['flous'])
        monstres += [{'name': n, 'age': a} for n, a in res['noms'].values() if a]
    # Ce que la coterie a vu dans la zone affichée : l'extension écarte ce que le jeu montre
    if zone and 'trolls' in ids:
        connus = {t['id'] for t in res['trolls']} | set(ids['trolls'])
        res['caches'] = [t for t in carte.dans_zone(hook.coterie, 'trolls', *zone) if t['id'] not in connus]
    elif zone and 'suivants' in ids:
        res['caches'] = [m for m in carte.dans_zone(hook.coterie, 'monstres', *zone) if m['id'] not in ids['suivants']]
        avec_maitre = carte._suivants()
        for m in res['caches']: m['suivant'] = m['id'] in avec_maitre
        monstres += [{'name': m['nom'], 'age': m['age']} for m in res['caches'] if m['age']]
    if 'monstres' in data: res['monstres'] = sg.req.bestiaire_check(monstres)
    if 'proies' in data: res['proies'] = proies.liste(hook, get_jwt_identity()) if hook.coterie.grouped else []
    if 'suivants' in ids:   # ceux que le jeu montre et ceux qu'il cache
        mobs = ids['suivants'] + [m['id'] for m in res.get('caches', ())]
        res['suivants'], res['blesses'] = mob_lookup.proprietaires(hook.coterie, mobs), recap.blesses(hook, mobs)
    return jsonify(res), 200

@webapp.route('/api/extension/<int:coterie_id>/fiche', endpoint='extension_fiche', methods=('POST',))
@extension_coterie_check
def extension_fiche(hook):
    """La réponse de /sciz troll ou /sciz mob (etre), /sciz bestiaire (nom, age) ;
    fiche nulle si la coterie n'en sait rien"""
    from modules import fiches   # au premier appel seulement : charge discord.py (14 Mo)
    data = request.get_json() or {}
    if 'nom' in data:
        return jsonify(fiche=fiches.bestiaire(str(data['nom']), str(data.get('age')))), 200
    etre = data.get('etre')
    if not isinstance(etre, int) or not 0 < etre < 2 ** 31:
        return jsonify(message='Une erreur est survenue...'), 400
    f = fiches.extension(hook.coterie, etre)
    membre = any(p.user_id == etre for p in hook.coterie.partages_actifs or [])   # ses PV exacts sont déjà dans sa fiche
    r = recap.bilan_pv(hook, etre, bestiaire=False) if f and not membre else None
    if r and (r['etat']['mort'] or r['mort'] or r['etat']['lo'] is not None):
        now = datetime.datetime.now()
        faits = ['%s %s' % (recap.heure(t, now), texte) for t, texte in r['lignes'][:-6:-1]]   # les 5 derniers
        f['fields'] = [{'name': 'Recap', 'value': '\n'.join(recap.resume(r, now) + faits), 'inline': False}] + [c for c in f.get('fields', []) if c['name'] != 'Blessure']
    return jsonify(fiche=f and {k: f[k] for k in ('title', 'description', 'fields', 'footer') if k in f}), 200

@webapp.route('/api/extension/<int:coterie_id>/proies', endpoint='extension_proies', methods=('GET', 'POST'))
@webapp.route('/api/echos/<int:coterie_id>/proies', endpoint='extension_proies', methods=('GET', 'POST'))
@lecture_check
def extension_proies(coterie_id):
    """Échos de chasse, depuis le jeu ou la carte : ce qu'un admin peut choisir, puis créer, modifier ou retirer"""
    coterie, moi = sg.db.session.get(Coterie, coterie_id), int(get_jwt_identity())
    if coterie is None or not coterie.grouped or not coterie.has_partage(moi, True):
        return jsonify(message='Réservé aux administrateurs de la coterie'), 403
    if request.method == 'GET':
        return jsonify(proies.choix(coterie)), 200
    data = request.get_json(silent=True)
    try:
        if isinstance(data, dict) and 'retire' in data:
            proies.retire(coterie, mob_id=data['retire'], echo=data.get('echo'))
        elif isinstance(data, dict) and 'ordre' in data:
            proies.ordonne(coterie, data.get('echo'), data['ordre'])
        elif isinstance(data, dict) and 'couleur' in data:
            proies.colore(coterie, data.get('echo'), data['couleur'])
        else:
            proies.donne(coterie, moi, data)
    except (TypeError, ValueError) as e:
        sg.db.session.rollback()
        return jsonify(message=str(e)), 400
    return jsonify(proies=proies.paires(moi, [coterie], {coterie.id})[coterie.id]), 200

@webapp.route('/api/extension/<int:coterie_id>/evenements', endpoint='extension_evenements', methods=('POST',))
@extension_coterie_check
def extension_evenements(hook):
    """Événements de la coterie sur cet être à ces heures du jeu (JJ/MM/AAAA HH:MM:SS, heure de Paris)"""
    data = request.get_json() or {}
    try:
        etre = int(data['etre'])
        heures = [datetime.datetime.strptime(h, '%d/%m/%Y %H:%M:%S') for h in data['heures'][:500]]
    except (TypeError, ValueError, KeyError):
        return jsonify(message='Une erreur est survenue...'), 400
    if not heures:
        return jsonify(evenements=[]), 200
    return jsonify(evenements=hook.get_events_for(etre, min(heures).timestamp() * 1000 - 5000, max(heures).timestamp() * 1000 + 5000, heures)), 200

@webapp.route('/api/extension/<int:coterie_id>/mail', endpoint='extension_mail', methods=('POST',))
@extension_coterie_check
def extension_mail(hook):
    """Mail de MountyHall d'un événement que l'extension montre pour cet être : mêmes règles que la ligne elle-même"""
    data = request.get_json() or {}
    try:
        numero, etre = int(data['mail']), int(data['etre'])
    except (TypeError, ValueError, KeyError):
        return jsonify(message='Une erreur est survenue...'), 400
    event = sg.db.session.get(Event, numero) if 0 < numero < 2 ** 31 else None
    t = event is not None and event.time is not None and event.time.timestamp() * 1000
    if not t or not any(e['mail'] == numero for e in hook.get_events_for(etre, t - 1000, t + 1000, [event.time])):
        return jsonify(fiche=None), 200
    return jsonify(fiche={'title': event.mail_subject or 'Mail de MountyHall', 'mail': mail_lisible(event.mail_body), 'footer': {'text': 'Reçu par %s (%d)' % (event.owner_nom, event.owner_id)}}), 200

# BESTIAIRE
# ÉCHOS (consignes des admins) : sciz.fr et la page intégrée au jeu par l'extension
def echos_route(chemin, methode, admin=True):
    def decore(f):
        @webapp.route('/api/echos/<int:coterie_id>' + chemin, endpoint=f.__name__, methods=(methode,))
        @lecture_check
        @wraps(f)
        def wrapper(coterie_id, **kwargs):
            coterie = sg.db.session.get(Coterie, coterie_id)
            if coterie is None or not coterie.grouped or not coterie.has_partage(int(get_jwt_identity()), admin):
                return jsonify(message='Réservé aux %s de la coterie' % ('administrateurs' if admin else 'membres')), 403
            try:
                f(coterie, **kwargs)
            except ValueError as e:
                sg.db.session.rollback()
                return jsonify(message=str(e)), 400
            res = jsonify(echos.liste(coterie, get_jwt_identity()))
            if methode != 'GET':
                return res
            res.headers['Cache-Control'] = 'private, no-cache'   # relue toutes les 10 s : rien à renvoyer si rien n'a changé
            res.add_etag()
            return res.make_conditional(request)
        return wrapper
    return decore

@echos_route('', 'GET', admin=False)
def get_echos(coterie): pass

@echos_route('', 'POST')
def set_echo(coterie): echos.enregistre(coterie, get_jwt_identity(), request.get_json())

@echos_route('/<int:id>', 'DELETE')
def delete_echo(coterie, id): echos.supprime(coterie, id)

@echos_route('/ordre', 'POST')
def ordre_echos(coterie): echos.ordonne(coterie, request.get_json())

@echos_route('/groupes', 'POST')
def set_echo_groupe(coterie): echos.enregistre_groupe(coterie, request.get_json())

@echos_route('/groupes/<int:id>', 'DELETE')
def delete_echo_groupe(coterie, id): echos.supprime_groupe(coterie, id)

@webapp.route('/api/echos/<int:coterie_id>/lu', endpoint='lu_echos', methods=('POST',))
@lecture_check
def lu_echos(coterie_id):
    coterie = sg.db.session.get(Coterie, coterie_id)
    ids = request.get_json()
    if coterie is None or not coterie.has_partage(int(get_jwt_identity())) or not isinstance(ids, list):
        return jsonify(message='Autorisation requise'), 403
    if not get_jwt().get('impersonated_by'):   # le dépannage ne lit pas à la place du joueur
        echos.marque_lus(coterie, [int(get_jwt_identity())], [i for i in ids if type(i) is int])
    return jsonify(non_lus=echos.non_lus(int(get_jwt_identity()), [coterie])[coterie_id]), 200

@webapp.route('/api/echos', endpoint='non_lus_echos', methods=('GET',))
@user_jwt_check
def non_lus_echos():
    user = sg.db.session.get(User, get_jwt_identity())
    return jsonify(echos.non_lus(user.id, [p.coterie for p in user.partages_actifs])), 200

# COMPTES DISCORD LIÉS (/sciz link)
@webapp.route('/api/discord', endpoint='comptes_discord', methods=('GET',))
@webapp.route('/api/discord/<string:id>', endpoint='comptes_discord', methods=('POST', 'DELETE'))
@user_jwt_check
def comptes_discord(id=None):
    q = sg.db.session.query(CompteDiscord).filter(CompteDiscord.user_id == int(get_jwt_identity()))
    if id is not None:
        compte = q.filter(CompteDiscord.discord_id == id)
        if request.method == 'DELETE':
            compte.delete()
        else:
            ping = (request.get_json() or {}).get('ping')
            if ping not in CompteDiscord.PINGS:
                return jsonify(message='Demande invalide.'), 400
            compte.update({'ping': ping})
        sg.db.session.commit()
    return jsonify([{'id': c.discord_id, 'nom': c.nom, 'ping': c.ping} for c in q.order_by(CompteDiscord.nom)]), 200

@webapp.route('/api/discord/code', endpoint='code_discord', methods=('POST',))
@user_jwt_check
def code_discord():
    if get_jwt().get('impersonated_by'):
        return jsonify(message='Impossible pendant le dépannage d\'un autre compte'), 403
    return jsonify(code=echos.code_discord(get_jwt_identity()), minutes=echos.CODE_MINUTES), 200

@webapp.route('/api/bestiaire', endpoint='get_bestiaire', methods=('POST',))
@lecture_check
def get_bestiaire():
    data = request.get_json()
    if 'name' not in data or 'age' not in data:
        return jsonify(message='Une erreur est survenue...'), 400
    espece = carte.espece(str(data.get('name')), [m for m, in sg.db.session.query(MetaMob.nom)])
    return jsonify(bestiaire=sg.req.bestiaire(data.get('name'), data.get('age')), espece=espece), 200

# MH CALL
@webapp.route('/api/mh_sp_call/<string:script>', endpoint='mh_sp_call', methods=('POST',))
@user_jwt_check
def mh_sp_call(script):
    # Sanity check
    user = sg.db.session.get(User, get_jwt_identity())
    type = 'Dynamique' if script in ['profil4', 'vue2'] else None
    if user is None or type is None:
        return jsonify(message='Une erreur est survenue...'), 400
    # Limits check : 20 pour soi-même, les 4 derniers des 24 de MountyHall restent aux admins de ses coteries
    if type == 'Dynamique' and user.nb_calls_today('Dynamique') >= MAX_SP_DYN_SOI:
        return jsonify(message='Maximum de %d appels aux scripts dynamiques en 24 heures atteint' % MAX_SP_DYN_SOI), 401
    # Actual call
    if sg.mc.call(user, [script], False, True):
        return jsonify(message='Appel a %s effectué !' % (script,)), 200
    return jsonify(message='Une erreur est survenue...'), 400


# Un admin rafraîchit le profil ou la vue d'un membre à sa place : dans la limite choisie par le trõll, ou jusqu'à 4 de plus
# après confirmation (force), jamais plus de 24 en 24 heures ; une minute au moins entre deux appels du même script
@webapp.route('/api/shares/<int:coterie_id>/appel/<int:user_id>/<string:script>', endpoint='appel_membre', methods=('POST',))
@user_jwt_check
def appel_membre(coterie_id, user_id, script):
    coterie = sg.db.session.get(Coterie, coterie_id)
    if coterie is None or not coterie.grouped or not coterie.has_partage(get_jwt_identity(), True) or not coterie.has_partage(user_id):
        return jsonify(message='Autorisation requise'), 401
    nom = {'profil4': 'Profil4', 'vue2': 'Vue2'}.get(script)
    user = sg.db.session.get(User, user_id)
    if nom is None or user is None:
        return jsonify(message='Une erreur est survenue...'), 400
    if not user.mh_api_key:
        return jsonify(message="Ce trõll n'a pas donné son mot de passe d'application MountyHall"), 400
    dernier = sg.db.session.query(func.max(MhCall.time)).filter(MhCall.user_id == user_id, MhCall.nom == nom).scalar()
    if dernier is not None and (datetime.datetime.now() - dernier).total_seconds() < 60:
        return jsonify(message='Appel déjà fait il y a moins d\'une minute'), 429
    n, limite = user.nb_calls_today('Dynamique'), user.appels_par_jour
    if n >= min(MAX_SP_DYN, limite + MAX_SP_DYN_ADMIN):
        return jsonify(message='Limite atteinte : %d appels dynamiques en 24 heures' % n), 401
    if n >= limite and not (request.get_json(silent=True) or {}).get('force'):
        return jsonify(message='%s : %d/%d appels dynamiques en 24 h.' % (user.nom, n, limite), depasse=True, faits=n - limite, permis=MAX_SP_DYN_ADMIN), 409
    debut = datetime.datetime.now()
    ok = sg.mc.call(user, [script], False, True)
    # Trace : l'appel est à son nom, fait par cet admin
    sg.db.session.query(MhCall).filter(MhCall.user_id == user_id, MhCall.nom == nom, MhCall.time >= debut).update({'par_id': get_jwt_identity()})
    sg.db.session.commit()
    if ok:
        return jsonify(message='Appel à %s effectué pour %s' % (script, user.nom), dyn24=n + 1, quand=datetime.datetime.now()), 200
    return jsonify(message='MountyHall n\'a pas répondu, ou a refusé l\'appel'), 400


# TROLLARIUM : fiche d'un trõll avec tout ce qu'une coterie de l'utilisateur en sait
@webapp.route('/api/trollarium/cherche', endpoint='trollarium_cherche', methods=('GET',))
@user_jwt_check
def trollarium_cherche():
    return jsonify([{'id': i, 'nom': n, 'race': r, 'niv': v} for i, n, r, v in troll_lookup.search_trolls(request.args.get('q', ''), 20)])


# Raccourcis d'une coterie : ses membres, et les trõlls de ses catégories de diplomatie ennemies dont elle sait quelque chose
@webapp.route('/api/trollarium/<int:coterie_id>/raccourcis', endpoint='trollarium_raccourcis', methods=('GET',))
@user_jwt_check
def trollarium_raccourcis(coterie_id):
    coterie = coterie_lisible(coterie_id)
    if coterie is None:
        return jsonify(message='Autorisation requise'), 401
    if coterie.id == 0:
        return jsonify({'membres': [], 'statuts': []})   # administrateur : tous les trõlls, par la recherche
    membres = sorted({p.user_id: p.user.nom or str(p.user_id) for p in coterie.partages_actifs if p.user is not None}.items(), key=lambda m: m[1].casefold())
    return jsonify({'membres': [{'id': i, 'nom': n} for i, n in membres],
                    'statuts': [s for s in diplomatie.statuts(coterie.id) if s['type'] == 'ennemi'] if coterie.grouped else []})


@webapp.route('/api/trollarium/<int:coterie_id>/ennemis', endpoint='trollarium_ennemis', methods=('GET',))
@user_jwt_check
def trollarium_ennemis(coterie_id):
    # À part des membres : la première lecture est longue
    coterie = coterie_lisible(coterie_id)
    if coterie is None:
        return jsonify(message='Autorisation requise'), 401
    ennemis = diplomatie.ennemis(coterie.id) if coterie.id != 0 and coterie.grouped else []
    if ennemis:
        profil, events, _ = troll_lookup.coterie_sharers(coterie)
        ids = sorted(e['id'] for e in ennemis)
        # Ce que la coterie en sait : une AA, un combat d'un membre avec au moins un jet, ou un profil partagé ; une position vue ne compte pas
        connus = troll_lookup.combattus(ids, events)
        connus = connus | {i for i in ids if i in profil and i not in connus and troll_lookup.troll_fiche(coterie, i, brut=True)[3].get('sp4')}
        ennemis = [e for e in ennemis if e['id'] in connus]
    return jsonify(ennemis)


@webapp.route('/api/trollarium/<int:coterie_id>/<int:troll_id>', endpoint='trollarium', methods=('GET',))
@lecture_check
def trollarium(coterie_id, troll_id):
    coterie = coterie_lisible(coterie_id)   # 0 : l'administrateur voit tout ce que SCIZ sait, le plus à jour
    if coterie is None:
        return jsonify(message='Autorisation requise'), 401
    tp, troll, capas, sources = troll_lookup.troll_fiche(coterie, troll_id, brut=True)
    fiche = {c.key: getattr(tp, c.key) for c in tp.__table__.columns} if tp is not None else {}
    if tp is not None:
        fiche['tour'] = tp.tour
    else:
        # Rien dans les vues ni d'AA : peut-être ses combats
        troll, sources = sg.db.session.get(Troll, troll_id), {'sp4': None, 'aa': None, 'seen': None, 'from_aa': set()}
        if troll is None:
            return jsonify(message='Trõll inconnu'), 404
    guilde = sg.db.session.execute(text('select nom from sciz.guilde where id = :g'), dict(g=troll.guilde_id)).scalar() if troll.guilde_id else None
    sortie = {'troll': {'id': troll.id, 'nom': troll.nom, 'race': troll.race, 'niv': troll.niv, 'guilde_id': troll.guilde_id, 'guilde': guilde, 'blason': troll.blason_uri},
              'fiche': fiche, 'capacites': capas,
              'sources': {'sp4': sources['sp4'], 'aa': sources['aa'], 'vu': sources['seen'], 'depuis_aa': sorted(sources['from_aa'])},
              'equipement': [], 'mouches': [], 'suivants': [], 'jets': [], 'profil': False}
    profil, events, _ = troll_lookup.coterie_sharers(coterie)
    q = lambda sql, **kw: [dict(r._mapping) for r in sg.db.session.execute(text(sql), dict(t=troll_id, **kw))]
    if troll_id in profil:
        # Équipement porté, mouches et suivants : avec le partage du profil
        sortie['profil'] = True
        sortie['equipement'] = q("""select p.tresor_id as id, p.nom, t.type, p.templates, p.effet, p.poids, p.equipe
            from sciz.tresor_private p left join sciz.tresor t on t.id = p.tresor_id
            where p.viewer_id = :t and p.emplacement = 'equipement' and p.contenant_id = :t and p.equipe > 0 order by p.equipe, p.nom""")
        sortie['mouches'] = q("select id, nom, type, age, presence from sciz.mouche where owner_id = :t order by type, age desc")
        sortie['suivants'] = q("""select distinct on (m.mob_id) m.mob_id as id, b.nom, m.pos_x, m.pos_y, m.pos_n, m.last_seen_at as vu
            from sciz.being_mob_private m join sciz.being b on b.id = m.mob_id where m.owner_id = :t
            order by m.mob_id, m.last_seen_at desc nulls last""")
    elif events:
        # Sans profil partagé : ses jets vus dans les combats des membres (attaques, défenses, résistances)
        # Tous ses combats ; on garde d'abord ceux vus par les membres (index event_id_owner : sans lire la table event, 13 Go),
        # puis on lit le détail des 150 plus récents seulement. En deux requêtes : jointes, Postgres choisit un plan de plus de 20 s
        ids = [i for i, in sg.db.session.execute(text("""select id from sciz.event_battle where att_id = :t union
            select id from sciz.event_battle where def_id = :t order by id desc"""), dict(t=troll_id))]
        if ids and coterie.id != 0:
            vus_membres = {i for i, in sg.db.session.execute(text("select id from sciz.event where id = any(:i) and owner_id = any(:o)"), dict(i=ids, o=list(events)))}
            ids = [i for i in ids if i in vus_membres]
        vus = set()
        for r in q("""select e.id as event_id, e.time, b.type, b.att_id = :t as attaque, case when b.att_id = :t then b.def_nom else b.att_nom end as autre,
                b.att, b.esq, b.par, b.ref, b.deg, b.pdv, case when b.att_id is null and b.type like 'Pi%ge %' then '~' || b.vie else b.vie::text end as vie, b.soin, b.sr, b.resi, b.stab, b.destab
            from sciz.event_battle b join sciz.event e on e.id = b.id where b.id = any(:i) order by b.id desc""", i=ids[:150]):
            cle = (r['time'], r['type'], r['att'], r['deg'], r['esq'])
            if cle not in vus and any(r[c] is not None for c in ('att', 'esq', 'par', 'ref', 'deg', 'resi', 'stab', 'destab', 'sr', 'pdv', 'soin')):
                vus.add(cle)
                sortie['jets'].append(r)
        sortie['jets'] = sorted(sortie['jets'], key=lambda r: r['time'], reverse=True)[:80]
    if tp is None and not sortie['jets']:
        return jsonify(message='Cette coterie ne sait rien de ce trõll'), 404
    return jsonify(sortie)


@webapp.route('/api/trollarium/<int:coterie_id>/mail/<int:event_id>', endpoint='trollarium_mail', methods=('GET',))
@user_jwt_check
def trollarium_mail(coterie_id, event_id):
    coterie = coterie_lisible(coterie_id)
    event = sg.db.session.get(Event, event_id)
    if coterie is None or event is None or (coterie.id != 0 and event.owner_id not in troll_lookup.coterie_sharers(coterie)[1]):
        return jsonify(message='Autorisation requise'), 401
    if coterie.id != 0 and coterie.filtre(event, sg.no.stringify(event, None, regroupe=False) or '', 'voliere', int(get_jwt_identity())):
        return jsonify(message='Votre coterie a masqué cet événement.'), 403
    return jsonify({'sujet': event.mail_subject, 'texte': mail_lisible(event.mail_body), 'time': event.time, 'owner_nom': event.owner_nom})


# DEFAULT ROUTE (redirect to VueJS client)
@webapp.route('/', defaults={'path': ''})
@webapp.route('/<path:path>')
def catch_all(path):
    return render_template('index.html')
