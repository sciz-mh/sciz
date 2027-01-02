#!/usr/bin/env python3
#coding: utf-8
#
# Échos : les consignes que les admins d'une coterie laissent à ses trõlls (sciz.fr, extension du jeu, /sciz echos)

# IMPORTS
from classes.coterie import Coterie
from classes.echo import CompteDiscord, Echo, EchoGroupe, EchoLu
from classes.user import User
from html import escape
from html.parser import HTMLParser
from itsdangerous import BadData, URLSafeTimedSerializer
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
import base64, datetime, re
from modules import proies
import modules.globals as sg

MAX = 100             # échos par coterie
GROUPES_MAX = 30
TAILLE_MAX = 900000   # octets, images comprises : nginx refuse une demande de plus de 1 Mo
CODE_MINUTES = 10

BALISES = {'b', 'strong', 'i', 'em', 'u', 's', 'ul', 'ol', 'li', 'p', 'div', 'a', 'span', 'font'}
COULEURS = {'#d32f2f', '#c86400', '#2e8b3d', '#1f78c8', '#8e44ad'}   # celles de EchosView.vue
IMAGE = re.compile(r'data:image/(png|jpeg|webp|gif);base64,([A-Za-z0-9+/]+={0,2})')
LIEN = re.compile(r'https?://[^\s"<>]+', re.I)


# LE TEXTE
class _Nettoie(HTMLParser):
    """Réécrit le HTML reçu : seules les balises connues passent, sans autre attribut qu'une adresse vérifiée"""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.ouvertes, self.muet, self.vide = [], [], 0, True

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        tag = 's' if tag == 'strike' else tag   # ce qu'écrivent les navigateurs
        if tag in ('script', 'style'):
            self.muet += 1
        elif tag == 'br':
            self.out.append('<br>')
        elif tag == 'img' and IMAGE.fullmatch(attrs.get('src') or ''):
            self.out.append('<img src="%s" alt="">' % attrs['src'])
            self.vide = False
        elif tag in BALISES:
            if tag == 'span':   # un trõll ou un groupe cité avec @
                cle = next((k for k in ('data-troll', 'data-groupe') if re.fullmatch(r'\d{1,9}', attrs.get(k) or '')), None)
                if cle is None:
                    return
                self.out.append('<span %s="%s">' % (cle, attrs[cle]))
            elif tag == 'font':
                if (attrs.get('color') or '').lower() not in COULEURS:
                    return
                self.out.append('<font color="%s">' % attrs['color'].lower())
            elif tag == 'a':
                if not LIEN.fullmatch(attrs.get('href') or ''):
                    return
                self.out.append('<a href="%s" target="_blank" rel="noopener noreferrer">' % escape(attrs['href']))
            else:
                self.out.append('<%s>' % tag)
            self.ouvertes.append(tag)

    def handle_endtag(self, tag):
        tag = 's' if tag == 'strike' else tag
        if tag in ('script', 'style'):
            self.muet = max(0, self.muet - 1)
        elif tag in self.ouvertes:
            while True:
                t = self.ouvertes.pop()
                self.out.append('</%s>' % t)
                if t == tag:
                    break

    def handle_data(self, data):
        if not self.muet:
            self.out.append(escape(data))
            self.vide = self.vide and not data.strip()


def nettoie(html):
    p = _Nettoie()
    p.feed(html)
    p.close()
    if p.vide:
        raise ValueError('L\'écho est vide.')
    return ''.join(p.out + ['</%s>' % t for t in reversed(p.ouvertes)])


def cites(html, genre='troll'):
    """Numéros des trõlls (ou des groupes) cités avec @ dans un texte déjà nettoyé"""
    return {int(t) for t in re.findall(r'<span data-%s="(\d+)">' % genre, html)}


class _Markdown(HTMLParser):
    MARQUES = {'b': '**', 'strong': '**', 'i': '*', 'em': '*', 'u': '__', 's': '~~'}

    def __init__(self, comptes, groupes):
        super().__init__(convert_charrefs=True)
        self.out, self.images, self.listes, self.liens = [], [], [], []
        self.comptes, self.groupes, self.ping, self.suite = comptes, groupes, False, ''

    def ligne(self):
        if self.out and not self.out[-1].endswith('\n'):
            self.out.append('\n')

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in self.MARQUES:
            self.out.append(self.MARQUES[tag])
        elif tag == 'span' and 'data-groupe' in attrs:   # « Tom(@Pom) » : le lecteur dans ce groupe
            self.suite = self.groupes.get(int(attrs['data-groupe']), '')
            self.out.append('**')
        elif tag == 'span':   # cité : une vraie mention s'il a lié son compte, sinon son nom en gras
            lies = self.comptes.get(int(attrs['data-troll']))
            self.ping = bool(lies)
            self.out.append(' '.join('<@%s>' % c for c, _ in lies) if lies else '**')
        elif tag == 'br':
            self.out.append('\n')
        elif tag in ('p', 'div'):
            self.ligne()
        elif tag in ('ul', 'ol'):
            self.ligne()
            self.listes.append(0 if tag == 'ol' else None)
        elif tag == 'li':
            self.ligne()
            if self.listes and self.listes[-1] is not None:
                self.listes[-1] += 1
                self.out.append('%d. ' % self.listes[-1])
            else:
                self.out.append('- ')
        elif tag == 'a':
            self.liens.append(attrs['href'])
            self.out.append('[')
        elif tag == 'img':
            genre, data = IMAGE.fullmatch(attrs['src']).groups()
            self.images.append((genre, base64.b64decode(data + '=' * (-len(data) % 4))))

    def handle_endtag(self, tag):
        if tag in self.MARQUES:
            self.out.append(self.MARQUES[tag])
        elif tag == 'span':
            if not self.ping:
                self.out.append('**' + (self.suite and '(%s)' % self.suite))
            self.ping, self.suite = False, ''
        elif tag in ('p', 'div', 'li'):
            self.ligne()
        elif tag in ('ul', 'ol'):
            self.listes.pop()
        elif tag == 'a':
            self.out.append('](%s)' % self.liens.pop())

    def handle_data(self, data):
        if self.ping:
            return
        # Une adresse écrite telle quelle reste cliquable : pas de barre oblique dedans
        self.out.append(re.sub(r'https?://\S+|[\\*_~`|]', lambda m: m[0] if len(m[0]) > 1 else '\\' + m[0], data))


def markdown(html, comptes={}, groupes={}):
    """(texte pour Discord, [(genre, octets)] des images) d'un texte déjà nettoyé. comptes : voir comptes_discord"""
    p = _Markdown(comptes, groupes)
    p.feed(html)
    p.close()
    return re.sub(r'\n{3,}', '\n\n', ''.join(p.out)).strip(), p.images


# QUI VOIT QUOI
def _destinataires(e, groupes, membres):
    """Numéros des membres actuels visés"""
    if e.general:
        return set(membres)
    return (set(e.trolls) | {t for g in e.groupes for t in groupes.get(g, ())}) & set(membres)


def _expire(e, now):
    return e.expiration is not None and e.expiration <= now


def _groupes(coterie_ids):
    return {g.id: g.trolls for g in sg.db.session.query(EchoGroupe.id, EchoGroupe.trolls).filter(EchoGroupe.coterie_id.in_(coterie_ids))}


def non_lus(user_id, coteries):
    """{coterie : nombre d'échos adressés à ce trõll et pas encore lus}, sans charger les textes"""
    ids = [c.id for c in coteries]
    if not ids:
        return {}
    now = datetime.datetime.now()
    rows = sg.db.session.query(Echo.id, Echo.coterie_id, Echo.general, Echo.trolls, Echo.groupes, Echo.expiration).filter(
        Echo.coterie_id.in_(ids),
        ~sg.db.session.query(EchoLu).filter(EchoLu.echo_id == Echo.id, EchoLu.user_id == user_id).exists()).all()
    groupes = _groupes(ids) if any(e.groupes for e in rows) else {}
    out = dict.fromkeys(ids, 0)
    for e in rows:
        if not _expire(e, now) and user_id in _destinataires(e, groupes, [user_id]):
            out[e.coterie_id] += 1
    return out


def titres(user_id, coteries):
    """{coterie : [{id, titre, neuf}]} des échos que ce trõll reçoit ou peut lire, par priorité, sans charger les textes.
    neuf : adressé à lui et pas encore lu"""
    ids = [c.id for c in coteries]
    if not ids:
        return {}
    now = datetime.datetime.now()
    rows = sg.db.session.query(Echo.id, Echo.coterie_id, Echo.titre, Echo.general, Echo.public, Echo.trolls, Echo.groupes, Echo.expiration, EchoLu.user_id.label('lu')).outerjoin(
        EchoLu, (EchoLu.echo_id == Echo.id) & (EchoLu.user_id == user_id)).filter(Echo.coterie_id.in_(ids)).order_by(Echo.rang, Echo.id).all()
    groupes = _groupes(ids) if any(e.groupes for e in rows) else {}
    out = {i: [] for i in ids}
    for e in rows:
        moi = user_id in _destinataires(e, groupes, [user_id])
        if not _expire(e, now) and (moi or e.public):
            out[e.coterie_id].append({'id': e.id, 'titre': e.titre, 'neuf': moi and e.lu is None})
    return out


def visibles(coterie, user_ids, admin=False):
    """[(écho, destinataires)] que ces trõlls peuvent lire, par priorité. Un admin voit tout, expirés compris."""
    now = datetime.datetime.now()
    membres = [p.user_id for p in coterie.partages_actifs or []]
    groupes = _groupes([coterie.id])
    out = []
    for e in sg.db.session.query(Echo).filter(Echo.coterie_id == coterie.id).order_by(Echo.rang, Echo.id):
        vises = _destinataires(e, groupes, membres)
        if admin or (not _expire(e, now) and (e.general or e.public or vises & set(user_ids))):
            out.append((e, vises))
    return out


def liste(coterie, user_id):
    """Ce que montre la page Échos à ce trõll"""
    user_id = int(user_id)
    admin = coterie.has_partage(user_id, True)
    trolls = {p.user_id: p.user.troll for p in coterie.partages_actifs or []}
    noms = {i: t.nom or str(i) for i, t in trolls.items()}
    vus = visibles(coterie, [user_id], admin)
    lus = {}
    for echo_id, u in sg.db.session.query(EchoLu.echo_id, EchoLu.user_id).filter(EchoLu.echo_id.in_([e.id for e, _ in vus])):
        lus.setdefault(echo_id, set()).add(u)
    now = datetime.datetime.now()
    iso = lambda d: d.isoformat(timespec='minutes') if d else None
    groupes = sg.db.session.query(EchoGroupe).filter(EchoGroupe.coterie_id == coterie.id).order_by(func.lower(EchoGroupe.nom)).all()
    noms_groupes = {g.id: g.nom for g in groupes}
    return {
        'coterie': {'id': coterie.id, 'nom': coterie.nom}, 'admin': admin, 'mes_groupes': [g.id for g in groupes if user_id in g.trolls],
        'membres': [{'id': i, 'nom': n, 'race': trolls[i].race, 'niv': trolls[i].niv, 'guilde': trolls[i].guilde.nom if trolls[i].guilde else None} for i, n in sorted(noms.items(), key=lambda x: x[1].lower())] if admin else [],
        'groupes': [{'id': g.id, 'nom': g.nom, 'trolls': [t for t in g.trolls if t in noms]} for g in groupes] if admin else [],
        'echos': [{
            'id': e.id, 'titre': e.titre, 'texte': e.texte, 'general': e.general, 'public': e.public, 'auteur': noms.get(e.auteur_id),
            'creation': iso(e.creation_datetime), 'expiration': iso(e.expiration), 'expire': _expire(e, now),
            'pour': [{'id': t, 'nom': noms[t], **({'lu': t in lus.get(e.id, ())} if admin else {})} for t in sorted(vises, key=lambda t: noms[t].lower())] if admin or not e.general else [],
            'moi': user_id in vises, 'lu': user_id in lus.get(e.id, ()),
            **({'trolls': [t for t in e.trolls if t in noms], 'groupes': [g for g in e.groupes if g in noms_groupes], 'noms_groupes': [noms_groupes[g] for g in e.groupes if g in noms_groupes]} if admin else {}),
        } for e, vises in vus]}


def marque_lus(coterie, user_ids, echo_ids):
    """Seuls comptent les échos adressés à chacun de ces trõlls"""
    now = datetime.datetime.now()
    lignes = [{'echo_id': e.id, 'user_id': u} for e, vises in visibles(coterie, user_ids) if e.id in set(echo_ids) for u in vises & set(user_ids)]
    if lignes:
        sg.db.session.execute(insert(EchoLu).values([dict(l, lu_datetime=now) for l in lignes]).on_conflict_do_nothing())
        sg.db.session.commit()


# ÉCRIRE (admins de la coterie : vérifié par l'appelant)
def _entiers(v, permis):
    v = v or []
    if not isinstance(v, list):
        raise ValueError('Demande invalide.')
    return sorted({i for i in v if type(i) is int and i in permis})


def enregistre(coterie, auteur_id, data):
    data = data if isinstance(data, dict) else {}
    titre = ' '.join(str(data.get('titre') or '').split())
    if not 1 <= len(titre) <= 60:
        raise ValueError('Donnez un titre à l\'écho, de 60 caractères au plus.')
    texte = data.get('texte')
    if not isinstance(texte, str):
        raise ValueError('L\'écho est vide.')
    if len(texte.encode()) > TAILLE_MAX:
        raise ValueError('L\'écho est trop lourd : retirez une image.')
    texte = nettoie(texte)
    general = data.get('general') is True
    groupes = _groupes([coterie.id])
    membres = {p.user_id for p in coterie.partages_actifs or []}
    trolls = [] if general else sorted(set(_entiers(data.get('trolls'), membres)) | cites(texte) & membres)   # cité : destinataire
    choisis = [] if general else sorted(set(_entiers(data.get('groupes'), groupes)) | cites(texte, 'groupe') & set(groupes))
    if not general and not trolls and not choisis:
        raise ValueError('Choisissez au moins un trõll ou un groupe.')
    expiration = data.get('expiration') or None
    if expiration is not None:
        try:
            expiration = datetime.datetime.strptime(expiration, '%Y-%m-%dT%H:%M')
        except (TypeError, ValueError):
            raise ValueError('Date d\'expiration invalide.')
    champs = dict(auteur_id=int(auteur_id), titre=titre, texte=texte, general=general, public=general or data.get('public') is True, trolls=trolls, groupes=choisis, expiration=expiration)
    if data.get('id') is None:
        nb, dernier = sg.db.session.query(func.count(Echo.id), func.max(Echo.rang)).filter(Echo.coterie_id == coterie.id).one()
        if nb >= MAX:
            raise ValueError('%d échos au plus par coterie : supprimez-en.' % MAX)
        sg.db.session.add(Echo(coterie_id=coterie.id, rang=(dernier or 0) + 1, creation_datetime=datetime.datetime.now(), **champs))
    else:
        e = sg.db.session.query(Echo).filter(Echo.coterie_id == coterie.id, Echo.id == data['id']).one_or_none() if type(data['id']) is int else None
        if e is None:
            raise ValueError('Cet écho n\'existe plus.')
        if (e.titre, e.texte) != (titre, texte):   # modifié : à relire par tous
            sg.db.session.query(EchoLu).filter(EchoLu.echo_id == e.id).delete()
        for k, v in champs.items():
            setattr(e, k, v)
    sg.db.session.commit()


def supprime(coterie, echo_id):
    sg.db.session.query(Echo).filter(Echo.coterie_id == coterie.id, Echo.id == echo_id).delete()
    sg.db.session.commit()


def ordonne(coterie, ids):
    if not isinstance(ids, list):
        raise ValueError('Demande invalide.')
    echos = {e.id: e for e in sg.db.session.query(Echo).filter(Echo.coterie_id == coterie.id).order_by(Echo.rang, Echo.id)}
    voulus = [i for i in dict.fromkeys(ids) if type(i) is int and i in echos]
    for n, i in enumerate(voulus + [i for i in echos if i not in voulus], 1):   # ceux ajoutés entre-temps restent à la fin
        echos[i].rang = n
    sg.db.session.commit()


def enregistre_groupe(coterie, data):
    data = data if isinstance(data, dict) else {}
    nom = str(data.get('nom') or '').strip()
    if not 1 <= len(nom) <= 40:
        raise ValueError('Le nom du groupe fait 40 caractères au plus.')
    trolls = _entiers(data.get('trolls'), {p.user_id for p in coterie.partages_actifs or []})
    if not trolls:
        raise ValueError('Choisissez au moins un trõll.')
    q = sg.db.session.query(EchoGroupe).filter(EchoGroupe.coterie_id == coterie.id)
    if q.filter(func.lower(EchoGroupe.nom) == nom.lower(), EchoGroupe.id != (data['id'] if type(data.get('id')) is int else 0)).count():
        raise ValueError('Un groupe porte déjà ce nom.')
    if data.get('id') is None:
        if q.count() >= GROUPES_MAX:
            raise ValueError('%d groupes au plus par coterie.' % GROUPES_MAX)
        sg.db.session.add(EchoGroupe(coterie_id=coterie.id, nom=nom, trolls=trolls))
    else:
        g = q.filter(EchoGroupe.id == data['id']).one_or_none() if type(data['id']) is int else None
        if g is None:
            raise ValueError('Ce groupe n\'existe plus.')
        avant, g.nom, g.trolls = g.trolls, nom, trolls
        proies.suit_groupe(coterie, g.id, avant, trolls)
    sg.db.session.commit()


def supprime_groupe(coterie, groupe_id):
    """Les échos déjà écrits gardent ses trõlls comme destinataires"""
    g = sg.db.session.query(EchoGroupe).filter(EchoGroupe.coterie_id == coterie.id, EchoGroupe.id == groupe_id).one_or_none()
    if g is None:
        return
    for e in sg.db.session.query(Echo).filter(Echo.coterie_id == coterie.id, Echo.groupes.contains([groupe_id])):
        e.trolls, e.groupes = sorted(set(e.trolls) | set(g.trolls)), [i for i in e.groupes if i != groupe_id]
    sg.db.session.delete(g)
    sg.db.session.commit()


# COMPTES DISCORD
def _signe():
    return URLSafeTimedSerializer(sg.conf[sg.CONF_WEB_SECTION][sg.CONF_WEB_SECRET], salt='discord')


def code_discord(user_id):
    return _signe().dumps(int(user_id))


def lie_discord(code, discord_id, nom):
    """Nom du trõll lié, ou None si le code est faux ou périmé"""
    try:
        user = sg.db.session.get(User, _signe().loads(code.strip(), max_age=CODE_MINUTES * 60))
    except BadData:
        return None
    if user is None:
        return None
    sg.db.session.execute(insert(CompteDiscord).values(discord_id=str(discord_id), user_id=user.id, nom=nom[:100]).on_conflict_do_update(
        index_elements=['discord_id', 'user_id'], set_={'nom': nom[:100]}))
    sg.db.session.commit()
    return '%s (%d)' % (user.troll.nom, user.id)


def comptes_discord(user_ids):
    """{trõll : [(compte, niveau)]} de ceux qui veulent être mentionnés"""
    out = {}
    for u, compte, ping in sg.db.session.query(CompteDiscord.user_id, CompteDiscord.discord_id, CompteDiscord.ping).filter(
            CompteDiscord.user_id.in_(list(user_ids)), CompteDiscord.ping != 'rien'):
        out.setdefault(u, []).append((compte, ping))
    return out


def niveau_mention(event, cles):
    """À partir de quel niveau (rang dans PINGS) cet événement mentionne son trõll ; cles : ses alertes.
    Un événement vient du mail d'un trõll : c'est lui qu'il concerne."""
    cible, suivant = getattr(event, 'def_id', None), getattr(event, 'suivant_id', None)
    if any(k != 'blessure' for k in cles):   # « blessure » parle de sa cible, pas de lui
        return 1
    if cible is not None and cible in (event.owner_id, suivant) and event.att_id != event.owner_id:
        return 2
    return 3


def mentionnes(event, cles, comptes):
    """Comptes à mentionner avec cet événement. comptes : {trõll : [(compte, niveau)]}"""
    niveau = niveau_mention(event, cles)
    return [compte for compte, ping in comptes.get(event.owner_id, ()) if CompteDiscord.PINGS.index(ping) >= niveau]


def mentions_groupes(coterie, noms, comptes, discord_id):
    """{groupe : ses trõlls liés à ce compte}, pour écrire « Tom(@Pom) » ; noms : {trõll du compte : nom}"""
    def un(t):
        return '<@%s>' % discord_id if any(c == str(discord_id) for c, _ in comptes.get(t, ())) else '@' + re.sub(r'([\\*_~`|])', r'\\\1', noms[t])
    return {g: ', '.join(dict.fromkeys(un(t) for t in trolls if t in noms)) for g, trolls in _groupes([coterie.id]).items()}


def trolls_discord(discord_id):
    return [u for u, in sg.db.session.query(CompteDiscord.user_id).filter(CompteDiscord.discord_id == str(discord_id))]


# AUTO-CONTRÔLE : python3 -m modules.echos
if __name__ == '__main__':
    from types import SimpleNamespace as N
    png = 'data:image/png;base64,iVBORw0KGgo='
    assert nettoie('<b onclick="x()">Tapez</b> <script>alert(1)</script><img src=x onerror=alert(1)>') == '<b>Tapez</b> '
    assert nettoie('<a href="javascript:x">a</a><a href="https://x.fr/?a=1&amp;b=2">b</a>') == 'a<a href="https://x.fr/?a=1&amp;b=2" target="_blank" rel="noopener noreferrer">b</a>'
    assert nettoie('<font color="#D32F2F" face="x">a</font><font color="red;x">b</font><strike>c</strike>') == '<font color="#d32f2f">a</font>b<s>c</s>'
    assert markdown('<font color="#d32f2f">a</font><s>c</s>')[0] == 'a~~c~~'
    assert nettoie('</div><ul><li>un<li>deux') == '<ul><li>un<li>deux</li></li></ul>'
    assert nettoie('&lt;script&gt;') == '&lt;script&gt;' and nettoie('<img src="%s">' % png) == '<img src="%s" alt="">' % png
    for vide in ('', '<p><br></p>', '<style>a</style>', '<img src="data:image/svg+xml;base64,AAAA">'):
        try:
            nettoie(vide)
        except ValueError:
            continue
        raise AssertionError(vide)
    t, images = markdown(nettoie('<div>Aller <b>au nord</b></div><ol><li>a_b</li><li>c</li></ol>https://x.fr/a_b<img src="%s">' % png))
    assert t == 'Aller **au nord**\n1. a\\_b\n2. c\nhttps://x.fr/a_b' and images[0][0] == 'png', t
    c = nettoie('<span onclick="x" data-troll="12">@A_b</span> <span style="x">non</span> <span data-troll="1x">x</span>')
    assert c == '<span data-troll="12">@A_b</span> non x' and cites(c) == {12} and cites(nettoie('&lt;span data-troll="3"&gt;')) == set(), c
    assert markdown(c)[0] == '**@A\\_b** non x' and markdown(c, {12: [('42', 'tout')]})[0] == '<@42> non x'
    c = nettoie('<span data-groupe="5" class="x">@T_m</span> !')
    assert c == '<span data-groupe="5">@T_m</span> !' and cites(c, 'groupe') == {5} and cites(c) == set()
    assert markdown(c)[0] == '**@T\\_m** !' and markdown(c, {}, {5: '<@42>'})[0] == '**@T\\_m**(<@42>) !', markdown(c, {}, {5: '<@42>'})
    e = N(general=False, trolls=[1, 9], groupes=[5])
    assert _destinataires(e, {5: [2, 3]}, [1, 2, 4]) == {1, 2}   # 9 et 3 ont quitté la coterie
    assert _destinataires(N(general=True), {}, [1, 2]) == {1, 2}
    comptes = {1: [(p, p) for p in CompteDiscord.PINGS]}
    subi, agit = N(owner_id=1, att_id=2, def_id=1, suivant_id=None), N(owner_id=1, att_id=1, def_id=2, suivant_id=None)
    assert mentionnes(subi, ['pv_bas'], comptes) == ['alertes', 'subis', 'tout'] and mentionnes(subi, [], comptes) == ['subis', 'tout']
    assert mentionnes(agit, ['blessure'], comptes) == ['tout'] and mentionnes(N(owner_id=1), [], comptes) == ['tout']
    assert mentionnes(N(owner_id=1, att_id=None, def_id=9, suivant_id=9), [], comptes) == ['subis', 'tout']   # piège sur son gowap
    assert mentionnes(N(owner_id=5), ['pv_bas'], comptes) == []
    print('echos : ok')
