#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from classes.event import Event
from classes.tresor import Tresor
from classes.tresor_meta import MetaTresor
from classes.tresor_private import EFFET_MAX, TresorPrivate
from classes.being_troll_private import TrollPrivate
from sqlalchemy import event, func, inspect, Column, Integer, String, Boolean, ForeignKey
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import relationship
from sqlalchemy.orm.attributes import set_committed_value
import re, modules.globals as sg


# CLASS DEFINITION
class tresorEvent(Event):

    # Constructor is handled by SqlAlchemy do not override

    # Unique identifier
    id = Column(Integer, ForeignKey('event.id', ondelete='CASCADE'), primary_key=True)
    # PA dépensés (« Cette action vous a coûté N PA »)
    pa = Column(Integer)
    # État et poids du trésor (« Intact », « Une Plum' »…)
    etat = Column(String(50))
    poids = Column(String(50))
    # Treasure identifier
    tresor_id = Column(Integer, ForeignKey('tresor.id'))   # vide : Reniflement, Minage raté, Taille ratée
    # Event type
    type = Column(String(50), nullable=False)
    # Name
    nom = Column(String(250))
    # Tresor type
    tresor_type = Column(String(50))
    # Templates
    templates = Column(String(250))
    # Mithril ?
    mithril = Column(Boolean, default=False)
    # Treasure effect
    effet = Column(String(EFFET_MAX))
    # X axis position
    pos_x = Column(Integer)
    # Y axis position
    pos_y = Column(Integer)
    # N axis position
    pos_n = Column(Integer)

    # Associations
    tresor = relationship('Tresor', primaryjoin='tresorEvent.tresor_id == Tresor.id')

    # SQL Table Mapping
    __tablename__ = 'event_tresor'
    __mapper_args__ = {
        'polymorphic_identity': 'Trésor',
        'inherit_condition': id == Event.id
    }

    # Début du type (les anciens événements gardent « Renifler », « Miner », « Tailler »), le plus précis d'abord
    ICONES = (('Mélange explosé', 'melange-explose.svg'), ('Mélange', 'cauldron.svg'), ('Réparation', 'reparation.svg'), ('Renif', 'reniflement.svg'),
              ('Minage raté', 'minage-rate.svg'), ('Miner sans', 'minage-rate.svg'), ('Min', 'minage.svg'), ('Taill', 'taille.svg'), ('Grattage', 'grattage.svg'),
              ('Concassage', 'concassage.svg'), ('Bidouille', 'bidouille.svg'), ('Perte', 'perte-de-tresors.svg'), ('Télékinésie', 'telekinesie.svg'))

    @hybrid_property
    def str_nom(self):
        return self.nom if self.nom is not None else self.tresor_type

    @hybrid_property
    def str_nom_complet(self):
        nom = self.str_nom
        if self.templates is not None: nom += ' ' + self.templates
        if self.mithril: nom += ' en Mithril'
        return nom

    # IDENTIFICATION DE MASSE : un mail, un événement par trésor en base, un seul affiché (comme battleEvent)
    PAR_CIBLE = ('tresor_id', 'nom', 'tresor_type', 'templates', 'mithril', 'effet', 'mail_body')

    VAGUES = ('Potion', 'Parchemin', 'Carte')   # trésor non identifié : le mail ne donne que son type

    @property
    def ramasse(self):
        return self.type == 'Ramassage'

    @property
    def cibles(self):
        """Trésors du mail s'il y en a au moins deux, sinon liste vide"""
        if not (self.type or '').endswith(('de masse', 'à la mort', 'Ramassage')):
            return []
        c = {int(m['tresor_id']): {'id': int(m['tresor_id']), 'nom': m['nom'].strip(), 'mithril': bool(m['mithril']), 'effet': m.groupdict().get('effet')}
             for m in re.finditer(sg.regex['tresorEvent_ramassage']['re_tresor'] if self.ramasse else sg.regex['tresorEvent']['re_idt_masse'], self.mail_body or '')}
        for t in c.values():   # carte : « Carte des Raccourcis : Grotte », comme dans build()
            t['nom'], sep, lieu = t['nom'].partition(' : ')
            t['effet'] = lieu or t['effet']
        for t in c.values():   # ce mail ne dit que « Potion » ou « Carte » : le nom connu de la fiche est plus utile
            if self.perte or (self.ramasse and t['nom'] in self.VAGUES):
                t['nom'] = self.nom_connu(t['id']) or t['nom']
        return list(c.values()) if len(c) > 1 and self.tresor_id is not None and int(self.tresor_id) in c else []

    @property
    def perte(self):
        return (self.type or '').startswith('Perte')

    def nom_connu(self, tresor_id):
        t = sg.db.session.get(TresorPrivate, (int(tresor_id), self.owner_id))
        return ' '.join(filter(None, (t.nom, (t.templates or '').strip(), 'en Mithril' if t.mithril else None))) if t is not None and t.nom else None

    @property
    def lancer(self):
        """Lancer de trésor : ((X, Y, N) visés, 'réussi', 'approximatif' ou None si le mail dit autre chose), sinon None"""
        if not (self.type or '').startswith('Lancer'):
            return None
        m = re.search(r'vers\s+la\s+caverne\s+située\s+en\s+X\s*=\s*(-?\d+)\s*\|\s*Y\s*=\s*(-?\d+)\s*\|\s*N\s*=\s*(-?\d+)', self.mail_body or '')
        if m is None:
            return None
        suite = self.mail_body[m.end():]
        return tuple(map(int, m.groups())), ('réussi' if re.search(r'tombé\s+exactement\s+dans\s+la\s+caverne\s+ciblée', suite)
                                             else 'approximatif' if re.search(r'tombé\s+aux\s+environs\s+de\s+la\s+cible', suite) else None)

    @property
    def lieu_texte(self):
        """Trésor identifié porté par un suivant : « sur Golem de Cuir [Mythique] … (6870730) » ; trésor envoyé par Télékinésie dans une tanière"""
        if self.lancer:
            (x, y, n), resultat = self.lancer
            return 'vers %d/%d/%d' % (x, y, n) + (', ' + resultat if resultat else '')
        m = re.search(r'avez\s+déplacé[^\n]+?(dans\s+le\s+stock\s+de\s+la\s+tanière)\s+\[(\d+)\]\s*([^\n]+?)\.?\s*\n', self.mail_body or '')
        if m:
            return '%s %s (%s)' % (m.group(1), m.group(3), m.group(2))
        # Identification de masse : le mail ne dit pas lequel des suivants
        m = re.search(r'trésors\s+se\s+trouvent\s+(?:(sur\s+un)\s+de\s+vos\s+(suivant)s|dans\s+le\s+lieu\s*:\s*([^\n]+?)\s*\[(\d+)\]\s*([^\n]+?)\s*\n)', self.mail_body or '')
        if m:
            return 'sur un suivant' if m.group(2) else 'dans %s %s (%s)' % (m.group(3).rstrip(' :'), m.group(5), m.group(4))
        m = re.search(r'trésor\s+se\s+trouve\s+sur\s+(?:une?\s+)?([^\n]+?\(\d+\))', self.mail_body or '') if (self.type or '').startswith('Identification') else None
        return 'sur ' + m.group(1) if m else None

    @property
    def doublon(self):
        return bool(self.cibles) and int(self.tresor_id) != self.cibles[0]['id']

    @property
    def resume(self):
        if self.doublon or not self.cibles:
            return None
        r = tresorEvent(**{c.key: getattr(self, c.key) for c in inspect(tresorEvent).column_attrs if c.key not in self.PAR_CIBLE})
        set_committed_value(r, 'owner', self.owner)   # nom du trõll, sans rattacher r à la session
        r.nom = ' '.join(filter(None, ('%d trésors' % len(self.cibles), self.lieu_texte)))
        return r

    @property
    def cibles_texte(self):
        # Même texte que pour un trésor seul, sans ce qui précède « : »
        return '\n'.join('- ' + re.sub(r'^[^:]*:\s*', '', sg.no.stringify(tresorEvent(tresor_id=c['id'], nom=c['nom'], mithril=c['mithril'], effet=c['effet'])))
                         for c in self.cibles)

    @property
    def effet_texte(self):
        """Effet sans ce que dit déjà le nom : « Potion de Pàïntûré (Pàïntûré | Durée : 2 tours) »"""
        nom = sg.flatten(self.nom or '')
        return ' | '.join(p.strip() for p in (self.effet or '').split('|') if not nom or re.search(r'\d', p) or sg.flatten(p).strip() not in nom) or None

    @property
    def reparation_texte(self):
        """Réparation : matériau ou objet sacrifié, puis outil (utilisé, détruit ou inadapté), lus dans le mail"""
        if not (self.type or '').startswith('Réparation'):
            return None
        res = []
        m = re.search(r'réparé\s+grâce\s+à\s+\[(\d+)\]\s*([^\n]+?)\s*(?:\(\d+\s+unités?\)\s*)?(?:\((\d+\s+unités?)\s+restantes?\)|qui\s+a\s+été\s+détruit)', self.mail_body or '')
        if m is not None:
            res.append('%s (%s ; %s)' % (m.group(2), m.group(1), 'reste ' + m.group(3) if m.group(3) else 'détruit'))
        m = re.search(r"outil\s+\(?\[(\d+)\]\s*([^\n]+?)\)?\s+(a\s+été\s+utilisé|a\s+rendu|a\s+été\s+détruit|n'est\s+pas\s+adapté)", self.mail_body or '')
        if m is not None:
            reste = re.search(r'Il\s+vous\s+en\s+reste\s+(\d+)\s+(utilisations?)', self.mail_body[m.end():])
            etat = 'détruit' if 'détruit' in m.group(3) else 'non adapté' if 'adapté' in m.group(3) else 'reste %s %s' % reste.groups() if reste else 'utilisé'
            res.append('outil %s (%s ; %s)' % (m.group(2), m.group(1), etat))
        return 'avec ' + ' et '.join(res) if res else None

    # Additional build logics
    def build(self):
        super().build()
        if self.type in ('Grattage', 'Mélange Magique', 'Réparation'):
            self.objets = self.lire_objets(self.mail_body)   # composants, ingrédients
        # Mélange explosé : pas de nouvelle potion, le trõll perd des PV ; l'événement porte le 1er ingrédient détruit
        if self.type == 'Mélange Magique' and getattr(self, 'degats', None) is not None:
            self.type = 'Mélange explosé'
            self.effet = 'PV -%s' % self.degats
            first = re.search(sg.regex['objets']['re_ingredient_detruit'], self.mail_body or '')
            if first is not None:
                self.tresor_id, self.nom = int(first.group('id')), first.group('nom').strip()
        if self.type == 'Réparation':
            m = re.search(r'a\s+été\s+(partiellement\s+)?réparé', self.mail_body or '')
            self.type = 'Réparation ratée' if m is None else 'Réparation partielle' if m.group(1) else 'Réparation'
        # Concassage : le trésor est recyclé en matériau (« Recyclé en 2 de Métal (17283962) ») et détruit
        if self.type == 'Concassage':
            if getattr(self, 'effet', None) is None:
                self.type = 'Concassage sans effet'
            else:
                self.effet = '%s %s' % (self.effet, self.materiau) + (' (%s)' % self.materiau_id if getattr(self, 'materiau_id', None) else '')
                self.objets = '%s (%s)' % (self.nom.strip(), self.tresor_id)
        # Grattage raté ou sans changement : pas de ligne « Le parchemin devient »
        if self.type == 'Grattage' and getattr(self, 'effet', None) is None:
            self.type = 'Grattage sans effet'
            self.tresor_type = 'Parchemin'
        # Travail de la Pierre : Renifler (trace d'un filon, sans trésor), Miner (minerai extrait), Tailler (matériau taillé)
        if self.type == 'Renifler':
            self.type = 'Reniflement'
            if getattr(self, 'nom', None):
                self.effet = 'filon ' + self.effet if getattr(self, 'effet', None) else 'aucun filon à portée'
        if self.type == 'Miner':
            self.type = 'Minage' if getattr(self, 'tresor_id', None) is not None else 'Minage raté'
        if self.type == 'Tailler':
            self.type = 'Taille' if getattr(self, 'tresor_id', None) is not None else 'Taille ratée'   # raté : le matériau se casse
            if self.type == 'Taille ratée' and getattr(self, 'morceau', None):
                self.effet = 'morceau de %s unités récupérable' % self.morceau
        # Fix Bidouille
        if self.type == 'Bidouille':
            self.tresor_type = self.type
            if getattr(self, 'tresor_id', None) is None:   # « Bidouille » seule ou « avec » un objet : une nouvelle bidouille est créée
                if getattr(self, 'nom', None) is None: self.type = 'Bidouille ratée'
                elif getattr(self, 'ingredient', None): self.effet = 'avec ' + self.ingredient
        # Fix TELEK
        if self.type == 'Télékinésie':
            if re.search(r'avez\s+déplacé', self.mail_body or ''):
                self.type += ' (déplacement)'
            else:
                self.type += ' (ramassage)'
            #self.tresor_type = re.sub('Gigots de Gob\'', 'Gigots de Gob', self.tresor_type)
        if (self.type or '').startswith('Lancer'):
            self.type = 'Lancer de trésor'
        # Adjust some values
        if self.nom is not None:
            self.nom = re.sub(r'\n', ' ', self.nom).strip()
            if self.nom == 'Malédiction':
                self.nom = 'Mission maudite'
                # FIXME MH : currently no identifier indicated in the mail for cursed mission
                # We fix this by generating one, going backward, hopefully not creating any collision
                self.tresor_id = min(-1, sg.db.session.query(func.min(Tresor.id)).scalar() - 1)
            # Special handling for maps
            res = re.search(r'(?s)((?P<nom>Carte des Raccourcis) : (?P<effet>\w+))', self.nom)
            if res is not None:
                self.nom = res.groupdict()['nom']
                self.effet = res.groupdict()['effet']
        if self.effet is not None:
            self.effet = re.sub(r'\n', ' ', self.effet).strip().encode()[:EFFET_MAX].decode('utf-8', 'ignore')
            if self.effet == '' or self.effet == u'Spécial':
                del self.effet
        if hasattr(self, 'mithril'): self.mithril = self.mithril is not None
        if self.perte:
            self.type = 'Perte de trésors à la mort'
        vague = self.ramasse and getattr(self, 'nom', None) in self.VAGUES
        if (self.perte or vague) and getattr(self, 'tresor_id', None):
            self.nom = self.nom_connu(self.tresor_id) or self.nom
        # Update from a metatresor if any matching
        empty_metatresor_id, self.nom, self.templates, self.tresor_type = MetaTresor.link_metatresor(self)
        if self.ramasse and re.match(r'\d', self.templates or ''):   # « 1612 Gigots de Gob » : le nombre reste devant
            self.nom, self.templates = '%s %s' % (self.templates.strip(), self.nom), None

    def icon(self):
        return next((i for debut, i in self.ICONES if (self.type or '').startswith(debut)), 'treasure-map-icon.svg')


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(tresorEvent, 'before_insert')
def upsert_targeted_tresor(mapper, connection, target):
    if target.tresor_id is None:
        return   # Renifler, Miner sans résultat, mélange explosé sans ingrédient lu : aucun trésor
    tresor = sg.db.session.get(Tresor, target.tresor_id)
    if tresor is None:
        tresor = Tresor(id=target.tresor_id, type=target.tresor_type)
        sg.db.upsert(tresor)


@event.listens_for(tresorEvent, 'after_insert')
def upsert_tresor_private(mapper, connection, target):
    if target.type == 'Mélange explosé' or target.tresor_id is None:
        return   # ingrédient détruit (« PV -N » n'est pas son effet), ou pas de trésor
    # Get or create the TresorPrivate
    tresor_private = sg.db.session.get(TresorPrivate, (target.tresor_id, target.owner_id))
    if tresor_private is None: tresor_private = TresorPrivate(tresor_id=target.tresor_id, viewer_id=target.owner_id)
    # Ce qui ne change pas (nom, templates…) s'applique toujours ; propriétaire, état et position seulement si le mail est récent
    if target.perte:   # tombé au sol ; le mail ne donne que le type du trésor
        tresor_private.nom = tresor_private.nom or target.nom
    elif not (target.ramasse and target.nom in target.VAGUES):   # « Potion » n'apprend rien, et cacherait le nom trouvé par un autre membre
        sg.copy_properties(target, tresor_private, ['nom', 'templates', 'mithril', 'effet', 'poids'], False)
    if not sg.stale(tresor_private, target.time):
        if target.type.startswith('Lancer'):
            # Sa case n'est sûre que si le lancer est exact ; un bonbon qui a satisfait quelqu'un a sans doute été mangé
            sur = target.lancer and target.lancer[1] == 'réussi' and not re.search(r'satisfaite?\s+de\s+votre\s+lancer', target.mail_body)
            tresor_private.owner_id = None
            tresor_private.pos_x, tresor_private.pos_y, tresor_private.pos_n = target.lancer[0] if sur else (None, None, None)
        elif target.ramasse:   # dans son sac : plus au sol
            tresor_private.owner_id, tresor_private.pos_x, tresor_private.pos_y, tresor_private.pos_n = target.owner_id, None, None, None
        elif target.perte or 'déplacement' in target.type: tresor_private.owner_id = None
        elif target.pos_x is None and not (target.lieu_texte or '').startswith('dans '): tresor_private.owner_id = target.owner_id
        sg.copy_properties(target, tresor_private, ['etat', 'pos_x', 'pos_y', 'pos_n'], False)
    sg.touch(tresor_private, target.time, target.owner_id)
    # Upsert it
    sg.db.upsert(tresor_private)
    # Trésor « à vos pieds » : le trõll qui l'identifie est sur cette case
    if target.pos_x is not None and target.type.startswith('Identification') and not target.doublon:
        TrollPrivate.seen_at(target, 'IdT')


@event.listens_for(tresorEvent, 'before_insert', propagate=True)
def play(mapper, connection, target):
    if target.perte or target.doublon: return   # rien de dépensé, ou déjà compté pour ce mail
    TrollPrivate.spend_pa(target.owner_id, int(target.pa) if target.pa is not None else 1, target.time)   # coût du mail, sinon 1 PA
    degats = re.match(r'PV -(\d+)$', target.effet or '') if target.type == 'Mélange explosé' else None
    if degats is not None:   # depuis effet : degats, posé par build(), ne survit pas au merge
        t = sg.db.session.get(TrollPrivate, (target.owner_id, target.owner_id))
        if t is not None and t.pdv is not None and not t.is_stale(target.time):
            t.pdv = max(0, int(t.pdv) - int(degats.group(1)))
            sg.db.upsert(t)
            target.effet += ' VIE %d' % t.pdv + ('/%d' % t.pdv_max if t.pdv_max else '')   # le mail ne donne pas les PV restants : ceux de la fiche après l'explosion


if __name__ == '__main__':   # python3 -m classes.event_tresor
    from types import SimpleNamespace
    def lu(suite, type_='Lancer de trésor'):
        e = SimpleNamespace(type=type_, mail_body='vous lancez votre [1] Menhir vers la caverne située en X = -23 | Y = 10 | N = -82.\n' + suite)
        e.lancer = tresorEvent.lancer.fget(e)
        return e.lancer, tresorEvent.lieu_texte.fget(e)
    assert lu("L'objet est tombé aux environs de la cible.") == (((-23, 10, -82), 'approximatif'), 'vers -23/10/-82, approximatif')
    assert lu("L'objet est tombé exactement dans la caverne ciblée.") == (((-23, 10, -82), 'réussi'), 'vers -23/10/-82, réussi')
    assert lu('Autre chose.') == (((-23, 10, -82), None), 'vers -23/10/-82') and lu('', 'Télékinésie') == (None, None)
    print('OK')
