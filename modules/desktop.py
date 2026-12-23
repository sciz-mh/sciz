#!/usr/bin/env python3
#coding: utf-8

# Notifications desktop (Web Push) : intégration personnelle, que chaque membre active par coterie et par navigateur.
# Un événement ne donne qu'UNE notification par navigateur, quel que soit le nombre de coteries qui le partagent.
# Clé du serveur : confs/desktop.pem (hors git). La changer oblige chacun à réactiver ses notifications.

# IMPORTS
from classes.coterie import Coterie
from classes.desktop_navigateur import Navigateur
from classes.event import Event
from classes.user_partage import Partage
from concurrent.futures import ThreadPoolExecutor
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy import asc, func
from types import SimpleNamespace
import base64, datetime, functools, json, jwt, os, re, requests, struct, time
import modules.alertes as alertes, modules.globals as sg

PEM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'confs', 'desktop.pem')
# Le serveur écrit à une adresse donnée par le client : seulement chez les services de notification des navigateurs
SERVICES = re.compile(r'https://(fcm\.googleapis\.com|jmt17\.google\.com|([\w-]+\.)*push\.services\.mozilla\.com|([\w-]+\.)*notify\.windows\.com|([\w-]+\.)*push\.apple\.com)/\S+')
CIBLE = 'desktop'        # nom de l'intégration dans les filtres
NAVIGATEURS_MAX = 10     # par joueur : les plus récents
DUREE = 3600             # ordinateur éteint plus longtemps : la notification est perdue, la Volière la garde
_facteurs = ThreadPoolExecutor(8)

b64 = lambda o: base64.urlsafe_b64encode(o).rstrip(b'=').decode()
unb64 = lambda t: base64.urlsafe_b64decode(t + '=' * (-len(t) % 4))
_point = lambda cle: cle.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


@functools.lru_cache(1)
def _cle():
    with open(PEM, 'rb') as f:
        return serialization.load_pem_private_key(f.read(), None)


def cle_publique():
    return b64(_point(_cle().public_key()))


def chiffre(texte, p256dh, auth, prive=None, sel=None):
    """Corps chiffré pour ce seul navigateur (RFC 8291, aes128gcm)"""
    lui, prive, sel = unb64(p256dh), prive or ec.generate_private_key(ec.SECP256R1()), sel or os.urandom(16)
    moi = _point(prive.public_key())
    derive = lambda n, sel_, info, secret: HKDF(hashes.SHA256(), n, sel_, info).derive(secret)
    ikm = derive(32, unb64(auth), b'WebPush: info\0' + lui + moi, prive.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), lui)))
    cle, nonce = derive(16, sel, b'Content-Encoding: aes128gcm\0', ikm), derive(12, sel, b'Content-Encoding: nonce\0', ikm)
    return sel + struct.pack('!IB', 4096, len(moi)) + moi + AESGCM(cle).encrypt(nonce, texte + b'\x02', None)


def message(event_id, texte):
    """« 17/12/26 15h08:11 Attaque de A sur B : PV -1 (…) » : l'action en titre, l'heure et la suite dessous"""
    heure, reste = re.fullmatch(r'(?:\d\d/\d\d/\d\d (\d\dh\d\d)(?::\d\d)?\s+)?(.*)', texte.strip(), re.S).groups()
    ligne, saut, suite = reste.partition('\n')
    titre, _, corps = ligne.partition(' : ')
    corps = ' | '.join(filter(None, (heure, corps))) + saut + suite
    return {'id': event_id, 'titre': titre[:150], 'corps': corps[:800]}   # 4 ko au plus une fois chiffré


def _recoivent(ev, tout=False):
    """[(navigateur, message)] pour cet événement : chaque navigateur une seule fois. tout : aussi l'événement sans alerte à ceux qui ne veulent que les alertes"""
    s = sg.db.session
    coteries = [c for c in s.query(Coterie).filter(Coterie.id.in_(s.query(Partage.coterie_id).filter(Partage.user_id == ev.owner_id)))
                if ev.owner_id in c.members_list_sharing(None, None, True, True)]
    navs = s.query(Navigateur).filter(Navigateur.coteries.overlap([c.id for c in coteries])).order_by(Navigateur.id).all() if coteries else []
    if not navs:
        return []
    texte, vus = sg.no.stringify(ev, sg.no.format_for('Desktop'), membres=set.intersection(
        *(set(c.members_list_sharing(None, None, True)) for c in coteries))), {}   # un seul texte : un poseur de piège connu de toutes ces coteries
    for c in coteries:
        partages = {p.user_id: p for p in c.partages_actifs}
        if not texte.strip() or c.masque(ev, texte, CIBLE, partages=partages):
            continue
        ici = [n for n in navs if c.id in n.coteries and n.user_id in partages]
        seules = [] if tout else [n for n in ici if c.id in n.alertes]
        alerte = alertes.dites(ev, SimpleNamespace(id=CIBLE, type='Desktop', coterie=c), c.alertes, set(partages))[1] if seules else None
        for n in ici:   # par adresse, pas par ligne : deux trõlls d'un même joueur n'en font qu'une
            if n not in seules:
                vus[n.endpoint] = n, message(ev.id, texte)   # la notification entière passe avant l'alerte seule d'une autre coterie
            elif alerte:
                vus.setdefault(n.endpoint, (n, {'id': ev.id, 'titre': 'Alerte SCIZ', 'corps': alerte[:800]}))
    return list(vus.values())


def destinataires(ids):
    """[(navigateur, message)] pour ces événements : au plus une fois le même navigateur par événement"""
    s, out = sg.db.session, []
    if not ids or s.query(Navigateur.id).first() is None:
        return out
    for ev in s.query(Event).filter(Event.id.in_(ids), Event.time > datetime.datetime.now() - datetime.timedelta(hours=24)).order_by(asc(Event.time)):
        out += [((n.endpoint, n.p256dh, n.auth), msg) for n, msg in _recoivent(ev)]
    return out


def derniere(nav):
    """Dernier événement que ce navigateur a dû recevoir, depuis 7 jours, ou un message d'exemple"""
    s = sg.db.session
    membres = {u for c in s.query(Coterie).filter(Coterie.id.in_(nav.coteries)) for u in c.members_list_sharing(None, None, True, True)}
    # shortcut: des filtres qui cachent les 100 derniers événements donnent l'exemple, à revoir si quelqu'un s'en plaint
    for ev in s.query(Event).filter(Event.owner_id.in_(membres), Event.time > datetime.datetime.now() - datetime.timedelta(days=7)).order_by(Event.time.desc(), Event.id.desc()).limit(100):
        for n, msg in _recoivent(ev, tout=True):
            if n.endpoint == nav.endpoint:
                return msg
    return {'titre': 'SCIZ', 'corps': 'Les notifications desktop fonctionnent. Aucun événement à vous renvoyer pour le moment.'}


def _poste(nav, msg):
    endpoint, p256dh, auth = nav
    try:
        jeton = jwt.encode({'aud': '/'.join(endpoint.split('/')[:3]), 'exp': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=12), 'sub': 'https://www.sciz.fr'}, _cle(), 'ES256')
        r = requests.post(endpoint, chiffre(json.dumps(msg, ensure_ascii=False).encode(), p256dh, auth), timeout=10, allow_redirects=False, headers={
            'Authorization': 'vapid t=%s, k=%s' % (jeton, cle_publique()), 'Content-Encoding': 'aes128gcm', 'TTL': str(DUREE), 'Urgency': 'high'})
        if r.status_code in (404, 410):   # navigateur désabonné ou disparu ; tout neuf, le service peut ne pas encore le connaître
            with sg.db.sessionMaker() as s:
                s.query(Navigateur).filter(Navigateur.endpoint == endpoint, Navigateur.creation_datetime < func.now() - datetime.timedelta(minutes=5)).delete()
                s.commit()
        elif r.status_code >= 300:
            sg.logger.warning('Notification desktop refusée (%s) : %s' % (r.status_code, r.text[:200]))
        return r.status_code
    except Exception as e:
        sg.logger.warning('Notification desktop non envoyée : %s' % type(e).__name__)


def envoyer(ids):
    """Sans attendre les réponses, et sans jamais gêner le traitement des mails"""
    try:
        for nav, msg in destinataires(ids):
            _facteurs.submit(_poste, nav, msg)
    except Exception as e:
        sg.db.session.rollback()
        sg.logger.warning('Notifications desktop : %s' % e)


def etat(user_id, endpoint):
    """Coteries dont ce navigateur reçoit les notifications pour ce joueur, et celles dont il ne veut que les alertes"""
    n = sg.db.session.query(Navigateur).filter(Navigateur.user_id == user_id, Navigateur.endpoint == endpoint).first()
    return {'cle': cle_publique(), 'coteries': n.coteries if n else [], 'alertes': n.alertes if n else []}


def regler(user_id, endpoint, p256dh, auth, coteries, seules=()):
    """Règle la liste complète des coteries de ce navigateur, et celles limitées aux alertes ; vide, il est oublié"""
    s = sg.db.session
    if not (isinstance(endpoint, str) and len(endpoint) <= 1000 and SERVICES.fullmatch(endpoint)):
        raise ValueError('Service de notification inconnu')
    try:
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), unb64(p256dh))
        assert len(unb64(auth)) == 16
    except Exception:
        raise ValueError('Clés du navigateur invalides')
    membre = {c.id for c in s.query(Coterie).filter(Coterie.id.in_([int(c) for c in coteries][:100])) if c.has_partage(user_id)}
    seules = sorted(membre & set(seules))
    n = s.query(Navigateur).filter(Navigateur.user_id == user_id, Navigateur.endpoint == endpoint).first()
    if not membre:
        if n: s.delete(n)
    else:
        if n is None:
            n = Navigateur(user_id=user_id, endpoint=endpoint)
            s.add(n)
        n.p256dh, n.auth, n.coteries, n.alertes = p256dh, auth, sorted(membre), seules
        s.flush()
        for vieux in s.query(Navigateur).filter(Navigateur.user_id == user_id).order_by(Navigateur.id.desc()).offset(NAVIGATEURS_MAX):
            s.delete(vieux)
    s.commit()
    return {'coteries': sorted(membre), 'alertes': seules}


def tester(user_id, endpoint):
    """Renvoie la dernière notification à ce seul navigateur, en attendant la réponse de son service"""
    n = sg.db.session.query(Navigateur).filter(Navigateur.user_id == user_id, Navigateur.endpoint == endpoint).first()
    if n is None:
        raise ValueError('Les notifications ne sont pas activées sur ce navigateur')
    # Un id neuf : avec celui de l'événement, le navigateur remplacerait sans rien dire la notification encore affichée
    code = _poste((n.endpoint, n.p256dh, n.auth), {**derniere(n), 'id': 'test-%d' % time.time()})
    if code in (404, 410):
        raise ValueError('Votre navigateur ne répond plus. Si vous venez d\'activer les notifications, réessayez dans une minute, sinon désactivez-les puis réactivez-les')
    if code is None or code >= 300:
        raise ValueError('Le service de notification de votre navigateur n\'a pas accepté l\'envoi, réessayez plus tard')


def oublier(endpoint):
    """Déconnexion : plus rien sur ce navigateur, pour aucun trõll. L'adresse n'est connue que de lui."""
    sg.db.session.query(Navigateur).filter(Navigateur.endpoint == endpoint).delete()
    sg.db.session.commit()


if __name__ == '__main__':
    # Exemple de la RFC 8291, annexe A
    prive = ec.derive_private_key(int.from_bytes(unb64('yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw'), 'big'), ec.SECP256R1())
    assert b64(chiffre(b'When I grow up, I want to be a watermelon', 'BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4', 'BTBZMqHH6r4Tts7J_aSIgg', prive, unb64('DGv6ra1nlYgDCS1FRnbzlw'))) == \
        'DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN'
    assert message(1, '17/12/26 15h08:11 Attaque de A (1) sur B (2) : PV -1 (VIE 3 : x)\nsuite') == {'id': 1, 'titre': 'Attaque de A (1) sur B (2)', 'corps': '15h08 | PV -1 (VIE 3 : x)\nsuite'}
    assert message(1, '17/12/26 15h06:03 Attaque esquivée')['corps'] == '15h06'
    assert len(json.dumps(message(1, 'õ' * 5000 + '\n' + 'õ' * 5000), ensure_ascii=False).encode()) < 3900
    ok = ('https://fcm.googleapis.com/fcm/send/a', 'https://updates.push.services.mozilla.com/wpush/v2/a', 'https://wns2-par02p.notify.windows.com/w/?token=a', 'https://web.push.apple.com/a')
    non = ('http://fcm.googleapis.com/a', 'https://localhost/a', 'https://fcm.googleapis.com@10.0.0.1/a', 'https://fcm.googleapis.com.mechant.fr/a', 'https://10.0.0.1/push.apple.com/a')
    assert all(map(SERVICES.fullmatch, ok)) and not any(map(SERVICES.fullmatch, non))
    print('OK')
