#!/usr/bin/env python3

# IMPORTS
from classes.event import Event
from classes.event_battle import battleEvent
from classes.event_cdm import cdmEvent
from classes.event_aa import aaEvent
from classes.event_tp import tpEvent
from classes.event_cp import cpEvent
from classes.event_tresor import tresorEvent
from classes.event_champi import champiEvent
from classes.event_follower import followerEvent
from classes.event_user import userEvent
from classes.event_move import moveEvent
from classes.tresor_private import TresorPrivate
from classes.champi_private import ChampiPrivate
from classes.lieu import Lieu
from classes.lieu_portail import Portail
from classes.lieu_piege import Piege
from classes.being import Being
from classes.being_troll_private import TrollPrivate
from sqlalchemy import Column, Integer, String, Text, ForeignKey, UniqueConstraint, asc, or_, and_
from sqlalchemy.orm import relationship, aliased

from modules import alertes
import requests, json, datetime
import modules.globals as sg

# CLASS DEFINITION
class Hook(sg.sqlalchemybase):

    # Constructor is handled by SqlAlchemy, do not override

    # Unique identifier
    id = Column(Integer, primary_key=True, autoincrement=True)
    # Coterie identifier
    coterie_id = Column(Integer, ForeignKey('coterie.id'))
    # Type of hook (can currently be Miaou or Discord)
    type = Column(String(50), nullable=False)
    # JWT
    jwt = Column(Text)
    # Last event pushed
    last_event_id = Column(Integer, ForeignKey('event.id', ondelete='SET NULL'))
    # channel_id
    channel_id = Column(String(30), nullable=True)

    # Associations
    coterie = relationship('Coterie', back_populates='hooks', primaryjoin='Hook.coterie_id == Coterie.id')

    # SQL Table Mapping
    __tablename__ = 'hook'
    __table_args__ = (UniqueConstraint('coterie_id', 'type', name='hook_coterie_id_type_key'), )

    # Ligne la plus récente par identifiant, en une requête (DISTINCT ON), rendue dans l'ordre demandé
    @staticmethod
    def _latest(query, key, ids, *order):
        rows = query.filter(key.in_(ids)).distinct(key).order_by(key, *order).all()
        by_id = {getattr(r, key.key): r for r in rows}
        return [by_id[i] for i in dict.fromkeys(int(i) for i in ids) if i in by_id]

    # Use the hook to get specific treasures
    def get_treasures_for(self, treasures_id):
        if self.jwt is None: return
        users_id = self.coterie.members_list_sharing(True, None, True)
        q = sg.db.session.query(TresorPrivate).join(TresorPrivate.tresor_meta).filter(TresorPrivate.viewer_id.in_(users_id))
        return [{
            'id': t.tresor_id,
            'type': t.type,
            'nom': t.nom,
            'templates': t.templates,
            'mithril': t.mithril,
            'effet': t.effet,
        } for t in self._latest(q, TresorPrivate.tresor_id, treasures_id[:100], TresorPrivate.last_reconciliation_at.desc().nullslast())]

    # Use the hook to get specific portals
    def get_portals_for(self, portals_id):
        if self.jwt is None: return
        users_id = self.coterie.members_list_sharing(True, None, True)
        res = sg.db.session.query(Portail) \
            .filter(and_(Portail.id.in_(portals_id[:100]), Portail.owner_id.in_(users_id))).all()
        return [{
            'id': tp.id,
            'owner_id': tp.owner_id,
            'owner_nom': tp.owner.nom if tp.owner else None,
            'creation': tp.creation_datetime,
            'pos_x_dst': tp.pos_x_dst,
            'pos_y_dst': tp.pos_y_dst,
            'pos_n_dst': tp.pos_n_dst
        } for tp in res]

    # Use the hook to get specific trolls
    def get_trolls_for(self):
        if self.jwt is None: return
        users_id = self.coterie.members_list_sharing(None, True, True, True)
        filters = ['statut', 'action', 'resistance', 'maitrise', 'corpulence', 'agilite', 'armure', 'vue', 'regeneration', 'degats', 'attaque', 'esquive', 'reflexe']
        q = sg.db.session.query(TrollPrivate).filter(TrollPrivate.viewer_id.in_(users_id))
        return [{
            'id': t.troll_id,
            'nom': t.troll.nom,
            'niv': t.troll.niv,
            'race': t.troll.race,
            'pdv': t.pdv,
            'pdv_max': t.pdv_max,
            'dla': t.next_dla.strftime('%d/%m %H:%M:%S') if t.next_dla else None,
            'fatigue': t.str_fatigue,
            'pa': t.pa,
            'concentration': t.concentration,
            'pos_x': t.pos_x,
            'pos_y': t.pos_y,
            'pos_n': t.pos_n,
            'statut': t.statut,
            'guilde_nom': t.troll.guilde.nom if t.troll.guilde else '',
            'guilde_id': t.troll.guilde.id if t.troll.guilde else '',
            'last_event_update_at': t.last_event_update_at,
            'last_profile_update_at': sg.max_datetime(t.last_sp4_update_at, t.last_reconciliation_at),
            'caracs': '\n'.join(sg.no.stringify(t, filters=filters, stringifyTrollCapa=False).split('\n')[1:])
        } for t in self._latest(q, TrollPrivate.troll_id, users_id, TrollPrivate.last_reconciliation_at.desc().nullslast())]

    # Use the hook to get specific mushrooms
    def get_mushrooms_for(self, mushrooms_id):
        if self.jwt is None: return
        users_id = self.coterie.members_list_sharing(True, None, True)
        q = sg.db.session.query(ChampiPrivate).filter(ChampiPrivate.viewer_id.in_(users_id), ChampiPrivate.nom != None)
        return [{
            'id': m.champi_id,
            'nom': m.nom,
            'qualite': m.qualite,
        } for m in self._latest(q, ChampiPrivate.champi_id, mushrooms_id[:100],
                                ChampiPrivate.last_event_update_at.desc().nullslast(), ChampiPrivate.last_seen_at.desc().nullslast())]

    # Use the hook to get specific traps
    def get_traps_for(self, pos_x, pos_y, pos_n, view_h, view_v):
        if self.jwt is None: return
        # Build the list of active users
        users_id = self.coterie.members_list_sharing(True, None, True)
        # Find the traps
        _traps = sg.db.session.query(Piege) \
            .filter(and_(Lieu.pos_x >= pos_x - view_h, Lieu.pos_x <= pos_x + view_h,
                         Lieu.pos_y >= pos_y - view_h, Lieu.pos_y <= pos_y + view_h,
                         Lieu.pos_n >= pos_n - view_v, Lieu.pos_n <= pos_n + view_v,
                         Lieu.owner_id.in_(users_id), Lieu.destroyed == False)) \
            .order_by(Lieu.last_seen_at.desc().nullslast()).all()
        return [{
            'id': t.id,
            'owner_id': t.owner_id,
            'pos_x': t.pos_x,
            'pos_y': t.pos_y,
            'pos_n': t.pos_n,
            'type': t.piege_type,
            'mm': t.piege_mm,
            'creation_datetime': sg.format_time(t.creation_datetime)
        } for t in _traps]

    # Use the hook to get specific events
    def get_events_for(self, being_id, start_time, end_time):
        if self.jwt is None: return
        # Build the list of active users
        users_id = self.coterie.members_list_sharing(None, None, True)
        # Find the events
        ismob = Being.is_mob(being_id)
        incoterie = being_id in users_id
        # General filter
        tf = and_(Event.time >= datetime.datetime.fromtimestamp(start_time / 1000.0),
                  Event.time <= datetime.datetime.fromtimestamp(end_time / 1000.0))
        af = and_(Event.owner_id.in_(users_id), tf)
        sf = and_(Event.owner_id == being_id, tf)
        # BATTLE events
        f = and_(af, or_(battleEvent.att_id == being_id,
                         battleEvent.def_id == being_id,
                         battleEvent.autre_id == being_id))
        u = sg.db.session.query(battleEvent.id, battleEvent.time).join(aliased(Event)).filter(f)
        # CDM events
        if ismob or incoterie:
            f  = and_(af, cdmEvent.mob_id == being_id) if ismob else sf
            u = u.union_all(sg.db.session.query(cdmEvent.id, cdmEvent.time).join(aliased(Event)).filter(f))
        # AA events
        if not ismob:
            if not incoterie:
                f = and_(af, aaEvent.troll_id == being_id)
            else:
                f = and_(tf, or_(aaEvent.troll_id == being_id,
                                 Event.owner_id == being_id))
            u = u.union_all(sg.db.session.query(aaEvent.id, aaEvent.time).join(aliased(Event)).filter(f))
        # CP events
        if incoterie:
            u = u.union_all(sg.db.session.query(cpEvent.id, cpEvent.time).join(aliased(Event)).filter(sf))
        # TP events
        if incoterie:
            u = u.union_all(sg.db.session.query(tpEvent.id, tpEvent.time).join(aliased(Event)).filter(sf))
        # TRESOR events
        if incoterie:
            u = u.union_all(sg.db.session.query(tresorEvent.id, tresorEvent.time).join(aliased(Event)).filter(sf))
        # CHAMPI events
        if incoterie:
            u = u.union_all(sg.db.session.query(champiEvent.id, champiEvent.time).join(aliased(Event)).filter(sf))
        # FOLLOWER events
        if ismob or incoterie:
            f  = and_(af, followerEvent.follower_id == being_id) if ismob else sf
            u = u.union_all(sg.db.session.query(followerEvent.id, followerEvent.time).join(aliased(Event)).filter(f))
        # USER events
        if incoterie:
            u = u.union_all(sg.db.session.query(userEvent.id, userEvent.time).join(aliased(Event)).filter(sf))
        # MOVE events
        if incoterie:
            u = u.union_all(sg.db.session.query(moveEvent.id, moveEvent.time).join(aliased(Event)).filter(sf))
        events = u.order_by(asc(Event.time)).limit(50).all()
        # Get the actual events
        events = sg.db.session.query(Event).filter(Event.id.in_([e[0] for e in events])).order_by(asc(Event.time)).all()
        # Stringify the events
        res = []
        partages = {p.user_id: p for p in self.coterie.partages_actifs or []}
        for event in events:
            # La cible d'un effet de zone : sa ligne à elle, pas la liste de toutes les cibles
            message = sg.no.stringify(event, sg.no.format_for(self.type), regroupe=not event.ligne_seule(being_id), membres=self.coterie.members_list_sharing(None, None, True))
            if self.coterie.masque(event, message, self.id, partages=partages, being_id=being_id):
                continue
            r = {'time': sg.format_time(event.time),
                 'message': message,
                 'owner_id': event.owner_id,
                 'owner_nom': event.owner_nom,
                 'icon': event.icon(),
                 }
            if isinstance(event, battleEvent):
                r['att_id'] = event.att_id
                r['att_nom'] = event.att_nom
                r['def_id'] = event.def_id
                r['def_nom'] = event.def_nom
            elif isinstance(event, cdmEvent):
                r['mob_id'] = event.mob_id
                r['mob_nom'] = event.mob_nom
            elif isinstance(event, tresorEvent):
                r['tresor_id'] = event.tresor_id
                r['tresor_nom'] = event.nom
            elif isinstance(event, champiEvent):
                r['champi_id'] = event.champi_id
                r['champi_nom'] = event.nom
            elif isinstance(event, aaEvent):
                r['troll_id'] = event.troll_id
                r['troll_nom'] = event.troll_nom
            elif isinstance(event, cpEvent):
                r['piege_id'] = event.piege_id
                r['piege_type'] = event.piege_type
            elif isinstance(event, tpEvent):
                r['portail_id'] = event.portail_id
            res.append(r)
        return res

    # Trigger the hook
    def trigger(self, force=False):
        if self.jwt is None and not force: return
        if self.last_event_id is None: self.last_event_id = 0
        # Build the list of active users
        users_id = self.coterie.members_list_sharing(None, None, True, None)
        users_id_withHookPropagation = self.coterie.members_list_sharing(None, None, True, True)
        # Find the events
        events = sg.db.session.query(Event).filter(Event.owner_id.in_(users_id), Event.id > self.last_event_id, datetime.datetime.now() - Event.time < datetime.timedelta(hours=24)).order_by(asc(Event.time)).all()
        # Stringify the events
        max_id, res = 0, []
        partages = {p.user_id: p for p in self.coterie.partages_actifs or []}
        reglages = self.coterie.alertes if self.type == 'Miaou' else {}
        for event in events:
            max_id = max(event.id, max_id)
            if event.owner_id in users_id_withHookPropagation:
                message = sg.no.stringify(event, sg.no.format_for(self.type), membres=users_id)
                if not self.coterie.masque(event, message, self.id, partages=partages):
                    cles, alerte = alertes.dites(event, self, reglages, set(partages))
                    if alerte:   # sous la notification, dans le même message
                        tous = '@room ' if any(self.coterie.message_everyone(k) for k in cles) else ''   # l'équivalent de @everyone sur Miaou
                        message = '\n'.join(([message] if message else []) + [tous + 'Alerte : ' + alerte])
                    res.append({'id': event.id, 'message': message})
        # Update the hook
        if max_id > 0 and self.last_event_id is not None and max_id > self.last_event_id:
            self.last_event_id = max_id
            sg.db.upsert(self)
        # If it's a reverse hook, push it
        if self.type in sg.conf[sg.CONF_HOOK_SECTION]:
            url = sg.conf[sg.CONF_HOOK_SECTION][self.type][sg.CONF_HOOK_URL]
            if url is not None and url != '':
                try:
                    requests.post(url, headers={'Authorization': self.jwt}, data={'events': json.dumps(res)})
                except Exception as e:
                    sg.logger.warning('Failed to push \'%s\' hook for group \'%s\' (%s) at url \'%s\' : %s' % (self.type, self.coterie.nom, self.coterie_id, url, e))
        return res
