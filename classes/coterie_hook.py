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
import requests, json, datetime, re
import modules.globals as sg

# CLASS DEFINITION
class Hook(sg.sqlalchemybase):

    # Constructor is handled by SqlAlchemy, do not override

    # Unique identifier
    id = Column(Integer, primary_key=True, autoincrement=True)
    # Coterie identifier
    coterie_id = Column(Integer, ForeignKey('coterie.id'))
    # Type of hook (Miaou, Discord, ou Mountyzilla : l'extension du jeu, sans jeton, gardée comme cible des filtres)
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

    # Les get_*_for ne contrôlent pas l'accès : les routes le font (membre de la coterie)
    # Use the hook to get specific treasures
    def get_treasures_for(self, treasures_id, maximum=100):
        users_id = self.coterie.members_list_sharing(True, None, True)
        q = sg.db.session.query(TresorPrivate).join(TresorPrivate.tresor_meta).filter(TresorPrivate.viewer_id.in_(users_id), TresorPrivate.appris(), TresorPrivate.nom != None)
        return [{
            'id': t.tresor_id,
            'type': t.type,
            'nom': t.nom,
            'templates': t.templates,
            'mithril': t.mithril,
            'effet': t.effet,
        } for t in self._latest(q, TresorPrivate.tresor_id, treasures_id[:maximum], TresorPrivate.last_event_update_at.desc().nullslast())]

    # Use the hook to get specific portals
    def get_portals_for(self, portals_id, maximum=100):
        users_id = self.coterie.members_list_sharing(True, None, True)
        res = sg.db.session.query(Portail) \
            .filter(and_(Portail.id.in_(portals_id[:maximum]), Portail.owner_id.in_(users_id))).all()
        return [{
            'id': tp.id,
            'owner_id': tp.owner_id,
            'owner_nom': '%s (%d)' % (tp.owner.nom, tp.owner_id) if tp.owner else None,
            'creation': tp.creation_datetime,
            'pos_x_dst': tp.pos_x_dst,
            'pos_y_dst': tp.pos_y_dst,
            'pos_n_dst': tp.pos_n_dst
        } for tp in res]

    # Use the hook to get specific trolls
    def get_trolls_for(self):
        users_id = self.coterie.members_list_sharing(None, True, True, True)
        q = sg.db.session.query(TrollPrivate).filter(TrollPrivate.viewer_id.in_(users_id))
        trolls = list(self._latest(q, TrollPrivate.troll_id, users_id, TrollPrivate.last_reconciliation_at.desc().nullslast()))
        from modules import carte   # carte importe les coteries
        src = carte.origines([(t.troll_id, t.last_seen_at, t.last_seen_by, t.last_seen_with, t.last_sp4_update_at) for t in trolls], users_id)
        return [{
            'id': t.troll_id,
            'nom': t.troll.nom,
            'vu_le': src[t.troll_id][0],
            'source': src[t.troll_id][1],
            'niv': t.troll.niv,
            'race': t.troll.race,
            'pdv': t.pdv,
            'pdv_max': t.pdv_max,
            'dla': t.next_dla.strftime('%d/%m %H:%M:%S') if t.next_dla else None,
            'dla_suivante': t.estimate_dla.strftime('%d/%m %H:%M:%S') if t.estimate_dla else None,
            'pa': t.pa,
            'pos_x': t.pos_x,
            'pos_y': t.pos_y,
            'pos_n': t.pos_n,
            'last_profile_update_at': sg.max_datetime(t.last_sp4_update_at, t.last_reconciliation_at),
        } for t in trolls]

    # Use the hook to get specific mushrooms
    def get_mushrooms_for(self, mushrooms_id, maximum=100):
        users_id = self.coterie.members_list_sharing(True, None, True)
        q = sg.db.session.query(ChampiPrivate).filter(ChampiPrivate.viewer_id.in_(users_id), ChampiPrivate.appris(), ChampiPrivate.nom != None)
        return [{
            'id': m.champi_id,
            'nom': m.nom,
            'qualite': m.qualite,
        } for m in self._latest(q, ChampiPrivate.champi_id, mushrooms_id[:maximum],
                                ChampiPrivate.last_event_update_at.desc().nullslast(), ChampiPrivate.last_seen_at.desc().nullslast())]

    # Use the hook to get specific traps
    def get_traps_for(self, pos_x, pos_y, pos_n, view_h, view_v):
        # Build the list of active users
        users_id = self.coterie.members_list_sharing(True, None, True)
        # Find the traps
        _traps = sg.db.session.query(Piege) \
            .filter(and_(Lieu.pos_x >= pos_x - view_h, Lieu.pos_x <= pos_x + view_h,
                         Lieu.pos_y >= pos_y - view_h, Lieu.pos_y <= pos_y + view_h,
                         Lieu.pos_n >= pos_n - view_v, Lieu.pos_n <= pos_n + view_v,
                         Lieu.owner_id.in_(users_id), Lieu.destroyed == False)) \
            .order_by(Lieu.last_seen_at.desc().nullslast()).all()
        from modules import carte   # carte importe les coteries
        degats = carte.degats_pieges(self.coterie, [t.id for t in _traps])
        return [{
            'id': t.id,
            'degats': degats.get(t.id),
            'owner_nom': '%s (%d)' % (t.owner.nom, t.owner_id) if t.owner else None,
            'pos_x': t.pos_x,
            'pos_y': t.pos_y,
            'pos_n': t.pos_n,
            'type': t.piege_type,
            'mm': t.piege_mm,
            'creation_datetime': sg.format_time(t.creation_datetime)
        } for t in _traps]

    # Use the hook to get specific events
    def get_events_for(self, being_id, start_time, end_time, heures=None):
        """heures : ne rendre que les événements à moins de 5 s d'une de ces heures (les 50 premiers sinon)"""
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
        events = u.order_by(asc(Event.time)).limit(50 if heures is None else 5000).all()
        if heures is not None:
            events = [e for e in events if any(abs((e[1] - h).total_seconds()) <= 5 for h in heures)][-500:]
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
                 'mail': event.id if event.mail_body else None,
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
        from modules import echos   # ici : il importe Coterie, qui importe ce fichier
        for event in events:
            max_id = max(event.id, max_id)
            if event.owner_id in users_id_withHookPropagation:
                message = sg.no.stringify(event, sg.no.format_for(self.type), membres=users_id)
                if not self.coterie.masque(event, message, self.id, partages=partages):
                    cles, alerte = alertes.dites(event, self, reglages, set(partages))
                    if alerte:   # sous la notification, dans le même message
                        tous = '@room ' if any(self.coterie.message_everyone(k) for k in cles) else ''   # l'équivalent de @everyone sur Miaou
                        message = '\n'.join(([message] if message else []) + [tous + 'Alerte : ' + alerte])
                    if self.type == 'Miaou' and message:   # son plugin MountyHall (!!oukonenest) attend l'année sur 4 chiffres
                        message = re.sub(r'^(\d\d/\d\d/)(\d\d )', r'\g<1>20\2', message)
                    # troll et niveau : le plugin Miaou en déduit qui mentionner
                    res.append({'id': event.id, 'message': message, 'troll': event.owner_id, 'niveau': echos.niveau_mention(event, cles)})
        # Update the hook
        if max_id > 0 and self.last_event_id is not None and max_id > self.last_event_id:
            self.last_event_id = max_id
            sg.db.upsert(self)
        # If it's a reverse hook, push it
        if self.type in sg.conf[sg.CONF_HOOK_SECTION]:
            url = sg.conf[sg.CONF_HOOK_SECTION][self.type][sg.CONF_HOOK_URL]
            if url and res:
                try:
                    requests.post(url, headers={'Authorization': self.jwt}, data={'events': json.dumps(res)}, timeout=10).raise_for_status()
                except Exception as e:
                    sg.logger.warning('Failed to push \'%s\' hook for group \'%s\' (%s) at url \'%s\' : %s' % (self.type, self.coterie.nom, self.coterie_id, url, e))
        return res
