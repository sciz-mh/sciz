#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from classes.event import Event
from classes.event_cdm import cdmEvent
from classes.event_aa import aaEvent
from classes.event_tresor import tresorEvent
from classes.event_battle import battleEvent
from classes.user_partage import Partage
from classes.coterie_hook import Hook
from operator import itemgetter
from sqlalchemy import event, inspect, Column, Integer, Boolean, String, JSON, desc, text
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm.exc import NoResultFound
from sqlalchemy.orm import relationship, with_polymorphic
import datetime
import modules.globals as sg
import sys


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

    @hybrid_property
    def mp_link(self):
        users_id = ''
        for partage in self.partages_actifs:
            users_id += str(partage.user_id) if users_id == '' else ',' + str(partage.user_id)
        return sg.conf[sg.CONF_MH_SECTION][sg.CONF_LINK_MP] + users_id

    @hybrid_property
    def px_link(self):
        users_id = ''
        for partage in self.partages_actifs:
            users_id += str(partage.user_id) if users_id == '' else ',' + str(partage.user_id)
        return sg.conf[sg.CONF_MH_SECTION][sg.CONF_LINK_PX] + users_id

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
    def partages_inactifs(self):
        if self.partages is not None:
            now = datetime.datetime.now()
            return list(filter(lambda x: x.pending or ((x.start is not None and x.start >= now) or (x.end is not None and now >= x.end)), self.partages))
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
    def partages_expires(self):
        if self.partages is not None:
            now = datetime.datetime.now()
            return list(filter(lambda x: (x.start is not None and x.start >= now) or (x.end is not None and now >= x.end), self.partages))
        return None

    @hybrid_property
    def partages_invitations(self):
        if self.partages is not None:
            now = datetime.datetime.now()
            return list(filter(lambda x: x.pending and ((x.start is None or x.start < now) and (x.end is None or now < x.end)), self.partages))
        return None

    def has_partage(self, user_id, admin=False):
        return any(p.user_id == user_id and (not admin or p.admin) for p in self.partages_actifs)

    def has_pending_partage(self, user_id):
        return any(p.user_id == user_id for p in self.partages_invitations)

    def update(self, updater_id, **kwargs):
        is_admin = self.has_partage(updater_id, True)
        if is_admin:
            for attr in ['nom', 'desc', 'blason_uri']:
                if attr in kwargs and kwargs.get(attr) is not None:
                    setattr(self, attr, kwargs.get(attr))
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
                        partage = sg.db.session.query(Partage).filter(Partage.coterie_id==self.id, Partage.user_id==id, Partage.end.is_(None)).order_by(desc(Partage.id)).first()
                        if partage:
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
                    partage.hookPropagation = user['partage']['hookPropagation']

        return sg.db.upsert(self)

    @classmethod
    def create(cls, user_id, nom, blason_uri, desc, grouped=True):
        coterie = Coterie(nom=nom, blason_uri=blason_uri, desc=desc, grouped=grouped)
        coterie = sg.db.upsert(coterie)
        # Create the hooks for this group
        for type in sg.conf[sg.CONF_HOOK_SECTION]:
            hook = Hook(coterie_id=coterie.id, type=type)
            hook = sg.db.upsert(hook)
        # Share of the user creating the group
        partage = Partage(coterie_id=coterie.id, user_id=user_id, admin=True, start=datetime.datetime.now())
        return sg.db.upsert(partage)

    # Get the events, version with a SQL "IN" which makes it very very slow
    def get_events_old(self, limit, offset, last_time, revert=False):
        # Build the list of active users
        users_id = self.members_list_sharing(None, None, True)
        # Find the events
        try:
            if not revert:
                events = sg.db.session.query(Event).filter(Event.owner_id.in_(users_id), Event.time > datetime.datetime.fromtimestamp(last_time / 1000.0)).order_by(desc(Event.time), desc(Event.id)).offset(offset).limit(limit).all()
            else:
                events = sg.db.session.query(Event).filter(Event.owner_id.in_(users_id), Event.time <= datetime.datetime.fromtimestamp(last_time / 1000.0)).order_by(desc(Event.time), desc(Event.id)).offset(offset).limit(limit).all()
        except NoResultFound as e:
            events = []
        # Stringify the events
        res = []
        for event in events:
            e = sg.row2dictfull(event)
            if e.get('id') is None:
                e['id'] = real_ids[id(event)]
            if isinstance(event, cdmEvent):
                e['mob_blason_uri'] = event.mob.blason_uri
                e['mob_link'] = event.mob.link
            if isinstance(event, aaEvent):
                e['troll_blason_uri'] = event.troll.blason_uri
                e['troll_link'] = event.troll.link
            if isinstance(event, tresorEvent):
                e['tresor_nom'] = event.str_nom_complet
                e['tresor_link'] = event.tresor.link
            if isinstance(event, battleEvent):
                e['att_blason_uri'] = event.att_being.blason_uri if event.att_being is not None else None
                e['def_blason_uri'] = event.def_being.blason_uri if event.def_being is not None else None
                e['autre_blason_uri'] = event.autre_being.blason_uri if event.autre_being is not None else None
                e['att_link'] = event.att_being.link if event.att_being is not None else None
                e['def_link'] = event.def_being.link if event.def_being is not None else None
                e['autre_link'] = event.autre_being.link if event.autre_being is not None else None
                e['subtype'] = event.subtype
                e['arm'] = event.arm
            e['owner_blason_uri'] = event.owner.blason_uri
            e['owner_link'] = event.owner.link
            obj = {'event': e, 'repr': sg.no.stringify(event), 'icon': event.icon()}
            res.append(obj)
        return res

    # Get the events, version Python "UNION" because Postgresql is too bad
    def get_events(self, limit, offset, last_time, revert=False, types=None):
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
            params = {'owners': list(users_id), 'n': offset + limit}
            if types:
                params['types'] = list(types)
            if since is not None:
                params['since'] = since
            events_id_time.extend((r[0], r[1]) for r in sg.db.session.execute(sql, params).fetchall())
        if not events_id_time:
            return []
        events_id = []
        seen = set()
        for event_id, event_time in sorted(events_id_time, key=itemgetter(1, 0), reverse=True):
            if event_id not in seen:
                seen.add(event_id)
                events_id.append(event_id)
        page = events_id[offset:offset + limit]
        if not page:
            return []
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
        preloaded = self._preload_event_relations(events)  # keep a reference: the identity map is weak
        #print('**** ' + datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S"))
        # Stringify the events
        res = []
        for event in events:
            e = sg.row2dictfull(event)
            if e.get('id') is None:
                e['id'] = real_ids[id(event)]
            if isinstance(event, cdmEvent):
                e['mob_blason_uri'] = event.mob.blason_uri
                e['mob_link'] = event.mob.link
            if isinstance(event, aaEvent):
                e['troll_blason_uri'] = event.troll.blason_uri
                e['troll_link'] = event.troll.link
            if isinstance(event, tresorEvent):
                e['tresor_nom'] = event.str_nom_complet
                e['tresor_link'] = event.tresor.link
            if isinstance(event, battleEvent):
                e['att_blason_uri'] = event.att_being.blason_uri if event.att_being is not None else None
                e['def_blason_uri'] = event.def_being.blason_uri if event.def_being is not None else None
                e['autre_blason_uri'] = event.autre_being.blason_uri if event.autre_being is not None else None
                e['att_link'] = event.att_being.link if event.att_being is not None else None
                e['def_link'] = event.def_being.link if event.def_being is not None else None
                e['autre_link'] = event.autre_being.link if event.autre_being is not None else None
                e['subtype'] = event.subtype
                e['arm'] = event.arm
            e['owner_blason_uri'] = event.owner.blason_uri
            e['owner_link'] = event.owner.link
            obj = {'event': e, 'repr': sg.no.stringify(event), 'icon': event.icon()}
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

    # Get the events, version with union to address performance issue
    def get_events_union_sql(self, limit, offset, last_time, revert=False):
        # Build the list of active users
        users_id = self.members_list_sharing(None, None, True)
        # Find the events
        eventsReq = []
        for user_id in users_id:
            event = sg.db.session.query(Event)
            if not last_time:
                event = event.filter(Event.owner_id == user_id)
            elif not revert:
                event = event.filter(Event.owner_id == user_id, Event.time > datetime.datetime.fromtimestamp(last_time / 1000.0))
            else:
                event = event.filter(Event.owner_id == user_id, Event.time <= datetime.datetime.fromtimestamp(last_time / 1000.0))
            #print(event.statement)
            eventsReq.append(event)
        if not eventsReq:
            return []
        print(eventsReq)
        events = eventsReq[0]
        other_events = eventsReq[1:]
        print(other_events)
        if other_events:
            events = events.union(*other_events)
        events = events.order_by(desc(Event.time), desc(Event.id)).offset(offset).limit(limit)
        print(events.statement)
        print('**** ' + datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S"))
        events = events.all()
        print(events)
        print('**** ' + datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S"))
