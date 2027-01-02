#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from classes.event import Event, mail_lisible
from classes.event_cdm import cdmEvent
from classes.event_aa import aaEvent
from classes.event_tresor import tresorEvent
from classes.event_champi import champiEvent
from classes.event_battle import battleEvent
from classes.user_partage import Partage
from classes.coterie_hook import Hook
from operator import itemgetter
from types import SimpleNamespace
from sqlalchemy import Column, Integer, Boolean, String, CheckConstraint, desc, text
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import relationship, with_polymorphic
from sqlalchemy.dialects.postgresql import JSONB
from modules.alertes import ALERTES, actives, reglage_valide
import unicodedata
import datetime, re
import modules.globals as sg
import sys


# Recherche par numéro : toutes les colonnes (indexées) qui portent un identifiant
# (trõll, monstre, suivant, lieu, piège, portail, trésor, champignon)
NUMEROS = ' union all '.join('select id from sciz.%s where %s = :numero' % c for c in
    [('event_battle', c) for c in ('att_id', 'def_id', 'autre_id', 'lieu_id', 'tresor_id', 'champi_id')] + [
    ('event_cdm', 'mob_id'), ('event_aa', 'troll_id'), ('event_follower', 'follower_id'), ('event_tresor', 'tresor_id'),
    ('event_champi', 'champi_id'), ('event_cp', 'piege_id'), ('event_tp', 'portail_id'), ('event_move', 'portail_id'), ('event', 'owner_id')])


def _norm(s, casse, accents):
    if not accents:
        s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    return s if casse else s.casefold()

MESSAGES = ('calendrier',)   # types de messages automatiques de SCIZ


def filtre_masque(filtres, event, texte, cible):
    """Vrai si ces filtres masquent l'événement pour cette cible. Sans « cibles », ils s'appliquent partout."""
    if not filtres:
        return False
    cibles = filtres.get('cibles')
    if cibles is not None and cible not in cibles:
        return False
    if event.sciz_type in (filtres.get('types_exclus') or []):
        return True
    texte = texte or ''
    return any(m.get('mot') and _norm(m['mot'], m.get('casse'), m.get('accents')) in _norm(texte, m.get('casse'), m.get('accents'))
               for m in filtres.get('mots') or [])

class _Ev:
    """Vue minimale d'un événement déjà rendu (dict) pour les filtres."""
    def __init__(self, e):
        self.owner_id, self.sciz_type, self.doublon = e.get('owner_id'), e.get('sciz_type'), e.get('doublon')

# CLASS DEFINITION
class Coterie(sg.sqlalchemybase):

    # Constructor is handled by SqlAlchemy, do not override

    # Unique identifier
    id = Column(Integer, primary_key=True, autoincrement=True)
    # Name
    nom = Column(String(150), nullable=False)
    # Description
    desc = Column(String(250))
    # URI for an avatar
    blason_uri = Column(String(500))
    # Type of Coterie, can be personnal or grouped
    grouped = Column(Boolean, default=True)
    # Filtres de la coterie (même forme que Partage.filtres), réglés par ses admins, en plus de ceux des membres
    filtres = Column(JSONB)
    # Catégories de la diplomatie, si la coterie les a changées : [{'cle', 'label', 'couleur'}] (voir modules/diplomatie.py)
    diplo_statuts = Column(JSONB)
    # Messages automatiques de SCIZ, par type ({"calendrier": false} pour en couper un) ; absent = activé.
    # Alertes (modules/alertes.py) dans le même dict, true ou un seuil : {"pv_bas": 30} ; absente = active, avec son seuil de départ.
    # « avec_everyone » : ceux qui préviennent tout le salon, {"avec_everyone": ["calendrier"]} ; absent = aucun.
    # « seuils » : ceux des alertes coupées, gardés pour l'écran
    messages = Column(JSONB)

    # Associations
    if 'iscord' in sys.argv[0]:
        # 20/03/2026 éviter l'écrasement des flags dans user_partage dans le hook discord
        partages = relationship('Partage', primaryjoin='Coterie.id == Partage.coterie_id', cascade='refresh-expire, expunge')
        print('Coterie partage read-only')
    else:
        # version originale début 2026
        partages = relationship('Partage', back_populates='coterie', primaryjoin='Coterie.id == Partage.coterie_id', cascade='all,delete-orphan')
    hooks = relationship('Hook', back_populates='coterie', primaryjoin='Coterie.id == Hook.coterie_id', cascade='all,delete-orphan')
    hook_miaou = relationship('Hook', primaryjoin='and_(Coterie.id == Hook.coterie_id, Hook.type == "Miaou")', uselist=False, viewonly=True)
    hook_discord = relationship('Hook', primaryjoin='and_(Coterie.id == Hook.coterie_id, Hook.type == "Discord")', uselist=False, viewonly=True)
    hook_mountyzilla = relationship('Hook', primaryjoin='and_(Coterie.id == Hook.coterie_id, Hook.type == "Mountyzilla")', uselist=False, viewonly=True)

    # SQL Table Mapping
    __tablename__ = 'coterie'
    __table_args__ = (CheckConstraint("btrim(nom) <> ''", name='coterie_nom_non_vide'), )

    @hybrid_property
    def mp_link(self):
        return sg.conf[sg.CONF_MH_SECTION][sg.CONF_LINK_MP] + ','.join(str(p.user_id) for p in self.partages_actifs)

    @hybrid_property
    def px_link(self):
        return sg.conf[sg.CONF_MH_SECTION][sg.CONF_LINK_PX] + ','.join(str(p.user_id) for p in self.partages_actifs)

    def members_list_sharing(self, view=None, profil=None, events=None, checkProp=None):
        users_id = []
        for partage in self.partages_actifs:
            if partage.user_id not in users_id:
                if (view is None or view == partage.sharingView)\
                        and (profil is None or profil == partage.sharingProfile)\
                        and (events is None or (partage.sharingEvents and (checkProp is None or partage.hookPropagation))):
                    users_id.append(partage.user_id)
        return users_id

    @hybrid_property
    def partages_actifs(self):
        if self.partages is not None:
            now = datetime.datetime.now()
            return list(filter(lambda x: not x.pending and ((x.start is None or x.start < now) and (x.end is None or now < x.end)), self.partages))
        return None

    @hybrid_property
    def partages_admins(self):
        if self.partages is not None:
            return list(filter(lambda x: x.admin, self.partages_actifs))
        return None

    @hybrid_property
    def partages_utilisateurs(self):
        if self.partages is not None:
            return list(filter(lambda x: not x.admin, self.partages_actifs))
        return None

    @hybrid_property
    def partages_invitations(self):
        if self.partages is not None:
            now = datetime.datetime.now()
            return list(filter(lambda x: x.pending and ((x.start is None or x.start < now) and (x.end is None or now < x.end)), self.partages))
        return None

    # Un événement est-il masqué pour la cible ('voliere' ou id de hook) ? Les filtres de la coterie
    # s'ajoutent à ceux de l'auteur. L'auteur voit toujours les siens (viewer_id).
    # being_id : liste propre à un être, où l'événement de cette cible est montré à part
    def masque(self, event, texte, cible, viewer_id=None, partages=None, being_id=None):
        if getattr(event, 'doublon', False) and (being_id is None or not event.ligne_seule(being_id)):
            return True
        return self.filtre(event, texte, cible, viewer_id, partages)

    def filtre(self, event, texte, cible, viewer_id=None, partages=None):
        """Masqué par les réglages de la coterie ou de son propriétaire"""
        # Coterie privée : la Volière n'est jamais filtrée, seules ses intégrations
        if (not self.grouped and cible == 'voliere') or (viewer_id is not None and event.owner_id == viewer_id):
            return False
        if partages is None:
            partages = {p.user_id: p for p in self.partages_actifs or []}
        p = partages.get(event.owner_id)
        return filtre_masque(self.filtres, event, texte, cible) or (p is not None and filtre_masque(p.filtres, event, texte, cible))

    def has_partage(self, user_id, admin=False):
        return any(p.user_id == user_id and (not admin or p.admin) for p in self.partages_actifs)

    def message_actif(self, cle):
        return (self.messages or {}).get(cle, True) is not False

    def message_everyone(self, cle):
        return cle in ((self.messages or {}).get('avec_everyone') or [])

    @property
    def alertes(self):
        """Réglages des alertes actives"""
        return actives(self.messages)

    @staticmethod
    def reglage_message_valide(cle, v):
        if cle == 'avec_everyone':
            return isinstance(v, list) and len(v) <= len(MESSAGES) + len(ALERTES) and all(isinstance(k, str) and (k in MESSAGES or k in ALERTES) for k in v)
        if cle == 'seuils':
            return isinstance(v, dict) and all(k in ALERTES and v[k] not in (True, False) and reglage_valide(k, v[k]) for k in v)
        return isinstance(v, bool) if cle in MESSAGES else cle in ALERTES and reglage_valide(cle, v)

    def has_pending_partage(self, user_id):
        return any(p.user_id == user_id for p in self.partages_invitations)

    def update(self, updater_id, **kwargs):
        is_admin = self.has_partage(updater_id, True)
        if is_admin:
            for attr in ['nom', 'desc', 'blason_uri']:
                if attr in kwargs and kwargs.get(attr) is not None:
                    setattr(self, attr, kwargs.get(attr))
            if not (self.nom or '').strip():
                raise ValueError('Le nom de la coterie ne peut pas être vide')
            self.nom = self.nom.strip()
            if 'filtres' in kwargs and self.grouped:
                self.filtres = kwargs.get('filtres')
            if 'messages' in kwargs:
                m = kwargs.get('messages')
                if isinstance(m, dict):
                    m = {k: v for k, v in m.items() if k not in ('ici', 'sans_everyone')}   # anciens réglages, remplacés par avec_everyone
                if not isinstance(m, dict) or any(not self.reglage_message_valide(k, v) for k, v in m.items()):
                    raise ValueError('Réglage des messages invalide')
                self.messages = m
        if 'partages' in kwargs and not self.grouped:
            # Coterie privée : seul le filtre des intégrations de son propriétaire se règle
            for user in kwargs['partages']['admins'] + kwargs['partages']['users']:
                if user['partage']['user_id'] == updater_id and 'filtres' in user['partage']:
                    for partage in self.partages_actifs:
                        if partage.user_id == updater_id:
                            partage.filtres = user['partage']['filtres']
        if 'partages' in kwargs and self.grouped:
            now = datetime.datetime.now()
            partages = kwargs.get('partages')
            # Add invites
            if is_admin:
                for id in partages['pendingToAdd']:
                    if not self.has_pending_partage(id) and not self.has_partage(id):  # not already invited nor member
                        partage = Partage(coterie_id=self.id, user_id=id, pending=True)
                        self.partages.append(partage)
            # Expire shares (members, and pending invitations, which cancels them)
            if is_admin:
                for id in partages['toExpire']:
                    if self.has_pending_partage(id) or self.has_partage(id):
                        for partage in sg.db.session.query(Partage).filter(Partage.coterie_id==self.id, Partage.user_id==id, Partage.end.is_(None)):   # une invitation peut être en double
                            partage.end = now
            # Update admins and users
            for user in partages['admins'] + partages['users']:
                partage = sg.db.session.query(Partage).filter(Partage.coterie_id==self.id, Partage.user_id==user['partage']['user_id'], Partage.pending.is_(False), Partage.end.is_(None)).first()
                if not partage:
                    continue
                if is_admin:
                    if not (partage.admin and len(self.partages_admins) <= 1):
                        partage.admin = user['partage']['admin']
                    partage.hookPropagation = user['partage']['hookPropagation']
                if partage.user_id == updater_id:
                    partage.sharingEvents = user['partage']['sharingEvents']
                    partage.sharingProfile = user['partage']['sharingProfile']
                    partage.sharingView = user['partage']['sharingView']
                    partage.sharingInventaire = user['partage'].get('sharingInventaire', partage.sharingInventaire)
                    partage.sharingInventaireGuilde = user['partage'].get('sharingInventaireGuilde', partage.sharingInventaireGuilde)
                    partage.hookPropagation = user['partage']['hookPropagation']
                    if 'filtres' in user['partage']:
                        partage.filtres = user['partage']['filtres']

        return sg.db.upsert(self)

    @classmethod
    def create(cls, user_id, nom, blason_uri, desc, grouped=True):
        nom = (nom or '').strip()
        if not nom:
            raise ValueError('Le nom de la coterie ne peut pas être vide')
        coterie = Coterie(nom=nom, blason_uri=blason_uri, desc=desc, grouped=grouped)
        coterie = sg.db.upsert(coterie)
        # Create the hooks for this group
        for type in sg.conf[sg.CONF_HOOK_SECTION]:
            hook = Hook(coterie_id=coterie.id, type=type)
            hook = sg.db.upsert(hook)
        # Share of the user creating the group
        partage = Partage(coterie_id=coterie.id, user_id=user_id, admin=True, start=datetime.datetime.now())
        return sg.db.upsert(partage)

    # Get the events, version Python "UNION" because Postgresql is too bad
    def get_events(self, limit, offset, last_time, revert=False, types=None, viewer_id=None, numero=None):
        if viewer_id is None and numero is None:
            return Coterie.render_events(self._events_ids(offset + limit, last_time, revert, types)[offset:], self.members_list_sharing(None, None, True))
        partages = {p.user_id: p for p in self.partages_actifs or []}
        voit = lambda r: viewer_id is None or not self.masque(_Ev(r['event']), r['repr'], 'voliere', viewer_id, partages)
        if numero is not None:
            owners = list(self.members_list_sharing(None, None, True))
            return Coterie.chercher_numero(numero, offset + limit, last_time, revert, types, owners, voit)[offset:]
        return Coterie._remplir(lambda n: self._events_ids(n, last_time, revert, types), voit, offset + limit, self.members_list_sharing(None, None, True))[offset:]

    # Des événements peuvent être masqués (filtres, cibles d'un même effet de zone) : on lit plus loin
    # jusqu'à remplir la page, sinon une page courte passerait pour la fin de la liste.
    @staticmethod
    def _remplir(lire, garde, want, membres=None):
        res, vus, n, groupes = [], set(), want, set()
        while True:
            ids = lire(n)
            nouveaux = [i for i in ids if i not in vus]
            vus.update(nouveaux)
            for r in Coterie.render_events(nouveaux, membres) if nouveaux else []:
                cle = (r['event']['owner_id'], r['repr']) if r['event'].get('groupe') else None   # vieux mails lus deux fois : un seul groupe
                if cle in groupes or not garde(r):
                    continue
                if cle: groupes.add(cle)
                res.append(r)
            # shortcut: au plus 1600 événements lus, une page plus masquée que cela reste courte
            if len(res) >= want or len(ids) < n or n >= 1600:
                return res[:want]
            n *= 2

    @staticmethod
    def chercher_numero(numero, want, last_time=0, revert=True, types=None, owners=None, voit=lambda r: True):
        """Événements où figure ce numéro (voir NUMEROS), les plus récents d'abord ; owners None : tous les trõlls"""
        if not 0 < numero < 2 ** 31:
            return []
        entier = re.compile(r'(?<!\d)%d(?!\d)' % numero)
        def garde(r):
            e = r['event']
            return not e.get('doublon') and (e['owner_id'] == numero or entier.search((r['repr'] or '') + ' ' + (e.get('mail_body') or ''))) and voit(r)
        return Coterie._remplir(lambda n: Coterie._numero_ids(numero, n, last_time, revert, types, owners), garde, want, owners)

    @staticmethod
    def _numero_ids(numero, n, last_time, revert, types, owners):
        s, cond, params = sg.db.session, 'e.time is not null', {'numero': numero, 'n': n}
        if owners is not None:
            cond, params['owners'] = cond + ' and e.owner_id = any(:owners)', owners
        if types:
            cond, params['types'] = cond + ' and e.sciz_type = any(:types)', list(types)
        if last_time:
            cond, params['since'] = cond + ' and e.time %s :since' % ('<=' if revert else '>'), datetime.datetime.fromtimestamp(last_time / 1000.0)
        s.execute(text('set local statement_timeout = 40000'))
        # Beaucoup de résultats : jointure dans les index seuls, car lire la table event (12 Go) coûte 4 ms par ligne
        if s.execute(text('select count(*) from (select 1 from (%s) t limit 301) c' % NUMEROS), params).scalar() > 300:
            s.execute(text('set local enable_nestloop = off'))
        ids = [r[0] for r in s.execute(text('select e.id, e.time from sciz.event e where e.id in (%s) and %s order by e.time desc, e.id desc limit :n' % (NUMEROS, cond)), params)]
        s.execute(text('set local enable_nestloop = on'))
        # Effet de zone : la cible cherchée est affichée dans l'événement principal du même mail
        return [r[0] for r in s.execute(text('select distinct f.id, f.time from unnest(cast(:ids as int[])) i join sciz.event e on e.id = i '
                                             'join sciz.event f on f.owner_id = e.owner_id and f.time = e.time order by f.time desc, f.id desc'), {'ids': ids})] if ids else []

    # Ids of the newest n events of the members, newest first
    def _events_ids(self, n, last_time, revert, types):
        # Build the list of active users
        users_id = self.members_list_sharing(None, None, True)
        # Find the events: the newest (offset + limit) dated events of each member,
        # merged and sorted newest first, then the requested page.
        # Events without date are skipped in SQL: Postgres sorts NULL first in a
        # descending order, so they used to fill the page and get dropped afterwards.
        events_id_time = []
        since = datetime.datetime.fromtimestamp(last_time / 1000.0) if last_time else None
        if users_id:
            # One round trip for all members (LATERAL: the per-member index scan on event_owner_time)
            time_cond, type_join = '', ''
            if types:
                # One ordered scan of the event_owner_type_time index (owner_id, sciz_type, time, id)
                # per member and type: with "= ANY(...)" Postgres would read every event of the type, then sort.
                type_join = ' CROSS JOIN unnest(CAST(:types AS varchar[])) AS t(ty)'
                time_cond += 'AND e.sciz_type = t.ty '
            if since is not None:
                time_cond += 'AND e.time <= :since' if revert else 'AND e.time > :since'
            sql = text('SELECT ev.id, ev.time FROM unnest(:owners) AS o(owner_id)' + type_join + ' CROSS JOIN LATERAL ('
                       ' SELECT e.id, e.time FROM ' + Event.__table__.name + ' e'
                       ' WHERE e.owner_id = o.owner_id AND e.time IS NOT NULL ' + time_cond +
                       ' ORDER BY e.time DESC, e.id DESC LIMIT :n) ev')
            params = {'owners': list(users_id), 'n': n}
            if types:
                params['types'] = list(types)
            if since is not None:
                params['since'] = since
            events_id_time.extend((r[0], r[1]) for r in sg.db.session.execute(sql, params).fetchall())
        events_id = []
        seen = set()
        for event_id, event_time in sorted(events_id_time, key=itemgetter(1, 0), reverse=True):
            if event_id not in seen:
                seen.add(event_id)
                events_id.append(event_id)
        return events_id[:n]

    # Events of the given ids, newest first, as the API sends them (also used by the admin page)
    @staticmethod
    def render_events(page, membres=None):
        # The page is already selected: no second offset here
        # One query for the events and all their subclass tables, then the related objects in batches:
        # loading them one by one costs a disk read each when the 12 GB event table is not in cache.
        events_poly = with_polymorphic(Event, '*')
        base_id = Event.__table__.c.id
        rows = sg.db.session.query(events_poly, base_id).filter(base_id.in_(page)).order_by(desc(Event.__table__.c.time), desc(base_id)).all()
        events = [r[0] for r in rows]
        # Some old events have no row in their detail table (mostly traps): their subclass "id" is NULL.
        # Keep them, with the id of the main event row.
        real_ids = {id(r[0]): r[1] for r in rows}
        preloaded = Coterie._preload_event_relations(events)  # keep a reference: the identity map is weak
        #print('**** ' + datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S"))
        # Stringify the events
        res = []
        for event in events:
            e = sg.row2dictfull(event)
            e['mail_body'] = mail_lisible(e['mail_body'])
            e['doublon'] = getattr(event, 'doublon', False)
            if getattr(event, 'cibles', None) and not e['doublon']:   # détails d'une seule cible : ils sont dans le texte
                e['groupe'] = True
                e.update({k: None for k in event.PAR_CIBLE if k != 'mail_body'})
            if e.get('id') is None:
                e['id'] = real_ids[id(event)]
            if isinstance(event, cdmEvent):
                e['mob_blason_uri'] = event.mob.blason_uri
                e['mob_link'] = event.mob.link
            if isinstance(event, aaEvent):
                e['troll_blason_uri'] = event.troll.blason_uri
                e['troll_link'] = event.troll.link
                e['troll_race'] = event.race or event.troll.race
            if isinstance(event, champiEvent) and e.get('groupe'):
                e['nom'] = '%d champignons identifiés' % len(event.cibles)
            if isinstance(event, tresorEvent):
                e['tresor_nom'] = event.str_nom_complet if not e.get('groupe') else '%d trésors %s' % (len(event.cibles), 'perdus' if event.perte else 'ramassés' if event.ramasse else 'identifiés')
                e['tresor_link'] = event.tresor.link if event.tresor is not None and not e.get('groupe') else None   # minage raté, reniflement
            if isinstance(event, battleEvent):
                e['att_blason_uri'] = event.att_being.blason_uri if event.att_being is not None else None
                e['def_blason_uri'] = event.def_being.blason_uri if e['def_id'] is not None and event.def_being is not None else None
                e['autre_blason_uri'] = event.autre_being.blason_uri if event.autre_being is not None else None
                e['att_link'] = event.att_being.link if event.att_being is not None else None
                e['def_link'] = event.def_being.link if e['def_id'] is not None and event.def_being is not None else None
                e['autre_link'] = event.autre_being.link if event.autre_being is not None else None
                e['subtype'] = event.subtype
                e['type'], e['capa_effet'] = event.type_texte, event.insulte_texte or event.nettoie_effet(e['capa_effet'], event.dir_for == 'retraite')
                e['arm'] = event.arm
            e['owner_blason_uri'] = event.owner.blason_uri
            e['owner_link'] = event.owner.link
            obj = {'event': e, 'repr': sg.no.stringify(event, membres=membres), 'icon': event.icon()}
            res.append(obj)
        del preloaded
        return res

    # Fill the session identity map with the objects the events point to, in a few batched queries,
    # so that their many-to-one relationships (owner, mob, beings, trésor…) resolve without SQL.
    @staticmethod
    def _preload_event_relations(events):
        from classes.being import Being
        from classes.being_mob import Mob
        targets, kept = {}, []
        def want(cls_name, value):
            if value is not None:
                targets.setdefault(cls_name, set()).add(value)
        for e in events:
            want('Being', e.owner_id)
            for attr in ('troll_id', 'att_id', 'def_id', 'autre_id', 'follower_id', 'mob_id'):
                want('Being', getattr(e, attr, None))
            for attr, cls_name in (('tresor_id', 'Tresor'), ('champi_id', 'Champi'), ('piege_id', 'Piege'),
                                   ('portail_id', 'Portail'), ('lieu_id', 'Lieu'), ('capa_meta_id', 'MetaCapa')):
                want(cls_name, getattr(e, attr, None))
        if 'Being' in targets:
            beings = with_polymorphic(Being, '*')
            loaded = sg.db.session.query(beings).filter(beings.id.in_(targets.pop('Being'))).all()
            kept.extend(loaded)
            # Mob blasons come from their meta mob
            meta_ids = {m.metamob_id for m in loaded if isinstance(m, Mob) and getattr(m, 'metamob_id', None) is not None}
            if meta_ids:
                from classes.being_mob_meta import MetaMob
                kept.extend(sg.db.session.query(MetaMob).filter(MetaMob.id.in_(meta_ids)).all())
        registry = {m.class_.__name__: m.class_ for m in sg.sqlalchemybase.registry.mappers}
        for cls_name, ids in targets.items():
            cls = registry.get(cls_name)
            if cls is not None:
                poly = with_polymorphic(cls, '*')
                kept.extend(sg.db.session.query(poly).filter(poly.id.in_(ids)).all())
        return kept


class ToutesCoteries:
    """Sélection de l'administrateur : tout ce que SCIZ sait, partagé ou non. Se lit comme une coterie (carte, fiches, Volière).
    À ne construire qu'après is_admin."""
    id = 0

    def __init__(self):
        oui = dict(start=None, sharingProfile=True, sharingEvents=True, sharingView=True, sharingInventaire=True, sharingInventaireGuilde=True, hookPropagation=True)
        self.partages_actifs = [SimpleNamespace(user_id=r[0], **oui) for r in sg.db.session.execute(text('select id from sciz."user"'))]

    members_list_sharing = Coterie.members_list_sharing

    def has_partage(self, user_id, admin=False):
        return not admin   # rien à modifier : pas de diplomatie commune

    def get_events(self, limit, offset, last_time, revert=False, types=None, viewer_id=None, numero=None):
        if numero is not None:
            return Coterie.chercher_numero(numero, offset + limit, last_time, revert, types)[offset:]
        cond, params = '', {}
        if last_time:
            cond, params['since'] = ' and time %s :since' % ('<=' if revert else '>'), datetime.datetime.fromtimestamp(last_time / 1000.0)
        if types:
            cond, params['types'] = cond + ' and sciz_type = any(:types)', list(types)
        sg.db.session.execute(text('set local statement_timeout = 20000'))   # un type rare oblige à parcourir loin
        lire = lambda n: [r[0] for r in sg.db.session.execute(text('select id from sciz.event where time is not null %s order by time desc, id desc limit :n' % cond), {**params, 'n': n})]
        return Coterie._remplir(lire, lambda r: not r['event'].get('doublon'), offset + limit)[offset:]
