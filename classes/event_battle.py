#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from classes.being import Being
from classes.being_mob import Mob
from classes.being_mob_private import MobPrivate
from classes.being_troll import Troll
from classes.being_troll_private import TrollPrivate
from classes.tresor import Tresor
from classes.tresor_private import TresorPrivate
from classes.event import camouflage_perdu, evenements, Event, mouches_perdues, PIEGE, sortilege_texte, subir_evenements, suivre_course
from classes.lieu_piege import Piege, retirer_pieges
from classes.capa_meta import MetaCapa
from sqlalchemy import text as sql, event, inspect, and_, Column, Integer, String, Boolean, ForeignKey
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import relationship
from modules import zone
from modules.mh_caller import MhCaller
import re, math, datetime
import modules.globals as sg


# CLASS DEFINITION
class battleEvent(Event):

    # Constructor is handled by SqlAlchemy do not override

    # Unique identifier
    id = Column(Integer, ForeignKey('event.id', ondelete='CASCADE'), primary_key=True)
    # PA dépensés (« Cette action vous a coûté N PA »)
    pa = Column(Integer)
    # Attacker ID
    att_id = Column(Integer, ForeignKey('being.id'))
    # Attacker name
    att_nom = Column(String(100))
    # Defender ID
    def_id = Column(Integer, ForeignKey('being.id'))
    # Defender ID
    def_nom = Column(String(100))
    # Interposing being ID
    autre_id = Column(Integer, ForeignKey('being.id'))
    # Interposing being name
    autre_nom = Column(String(100))
    # Place id (for example a trap if trigerred)
    lieu_id = Column(Integer, ForeignKey('lieu.id'))
    # Treasure id (if one used or affected)
    tresor_id = Column(Integer, ForeignKey('tresor.id'))
    # Treasure name (if one used or affected)
    tresor_nom = Column(String(255))
    # Mushroom id (if one used)
    champi_id = Column(Integer, ForeignKey('champi.id'))
    # Meta capa id
    capa_meta_id = Column(Integer, ForeignKey('capa_meta.id'))
    # Event type
    type = Column(String(250))
    # ATT rolled
    att = Column(Integer)
    # ESQ rolled
    esq = Column(Integer)
    # PAR rolled
    par = Column(Integer)
    # REF rolled
    ref = Column(Integer)
    # DEG rolled
    deg = Column(Integer)
    # Destabilization rolled
    destab = Column(Integer)
    # Stabilization rolled
    stab = Column(Integer)
    # Lost life points
    pdv = Column(Integer)
    # Remaining life points of the defender or interposing being
    vie = Column(Integer)
    # Life points healed
    soin = Column(Integer)
    # Life points sacrified
    blessure = Column(Integer)
    # Threshold of resistance
    sr = Column(Integer)
    # Resistance rolled
    resi = Column(Integer)
    # Flag 'resisted' ? (Sometimes no sr/resi, just the flag)
    flag_resist = Column(Boolean)
    # Special ability description
    capa_desc = Column(String(5000))
    # Special ability effect
    capa_effet = Column(String(5000))
    # Special ability duration (T)
    capa_tour = Column(Integer)
    # X axis position (Trap, tracking, etc.)
    pos_x = Column(Integer)
    # Y axis position (Trap, tracking, etc.)
    pos_y = Column(Integer)
    # N axis position (Trap, tracking, etc.)
    pos_n = Column(Integer)
    # Direction for what?
    dir_for = Column(String(50))
    # X axis direction (Retreat, tracking, etc.)
    dir_x = Column(String(25))
    # Y axis direction (Retreat, tracking, etc.)
    dir_y = Column(String(25))
    # N axis direction (Retreat, tracking, etc.)
    dir_n = Column(String(25))
    # Massacre
    massacre = Column(Boolean)

    @hybrid_property
    def pv(self):
        if self.pdv is not None:
            return self.pdv
        return self.deg

    @hybrid_property
    def str_vie(self):
        return None if self.vie is None or int(self.vie) < 1 else self.vie

    @hybrid_property
    def arm(self):
        arm = None
        if all(attr is not None for attr in [self.deg, self.pv]):
            arm = int(self.deg) - int(self.pv)
        arm = None if arm is None or arm < 1 else arm
        return arm

    @hybrid_property
    def esquive_parfaite(self):
        if self.type == 'Prendre un portail': return False
        if all(attr is not None for attr in [self.att, self.esq]):
            return int(self.esq) > int(self.att) * 2
        elif all(attr is not None for attr in [self.destab, self.stab]):
            return int(self.stab) > int(self.destab) * 2
        return False

    @hybrid_property
    def parade(self):
        if all(attr is not None for attr in [self.par, self.att, self.esq]):
            return int(self.esq) + int(self.par) >= int(self.att)
        return False

    # Lancer de Créature (type Percution) : att = lanceur, def = celui que le mail blesse, autre = l'autre être.
    # Mail du lanceur (owner = att) : « de <lancé> sur <cible> » ; autres mails : « de <propriétaire> contre <autre> ».
    @property
    def _percution(self):
        return (self.type or '').lower().startswith('percution') and self.autre_being is not None

    @property
    def lanceur_percution(self):
        return self._percution and self.owner_id == self.att_id

    @property
    def suivant_id(self):
        """Numéro du suivant du destinataire du mail : nommé par le sujet, sinon le monstre visé quand le destinataire n'a pas pris part à l'action"""
        sujet = self.mail_subject or ''
        m = re.search(r'Suivant\s*:\s.*?\((\d+)\)\s*-', sujet)
        if m:
            return int(m.group(1))
        if re.search(r'Attaquant\s*-\s*Suivant', sujet):
            return self.att_id
        if self.def_id is not None and Mob.is_mob(self.def_id) and self.owner_id not in (self.att_id, self.def_id, self.autre_id) \
                and re.search(r'Sortilège\s+sur\s+(?:une?\s|Suivant)|Résultat\s+(?:de\s+la\s+Potion|du\s+Parchemin)', sujet):
            return self.def_id

    def nomme(self, b):
        nom = b.nom_complet.replace(' %s (' % self.marque, ' (') if self.marque else b.nom_complet   # la marque est affichée à part
        return nom + (' (suivant de %s)' % self.owner.nom if b.id == self.suivant_id and Mob.is_mob(b.id) and self.owner is not None else '')

    @property
    def att_texte(self):
        b = (self.autre_being if self.lanceur_percution else self.def_being) if self._percution else self.att_being
        if b is None:
            b = self.def_being if self.sur_soi or (self.type == 'Pistage' and self.def_id == self.owner_id) else None   # on peut se pister soi-même
        return self.poseur_texte if b is None else ('par ' if re.search(r'programm', self.type_texte or '', re.I) else 'de ') + self.nomme(b)

    @property
    def def_texte(self):
        if self._percution and not self.lanceur_percution:
            return 'contre ' + self.nomme(self.autre_being)
        if self.sur_soi:
            return 'sur soi-même'
        cible = self.def_being or self.cible_neige
        return None if cible is None else 'sur ' + self.nomme(cible)

    @property
    def cible_neige(self):
        """Le lanceur d'une boule de neige reçoit deux mails : « X lui a lancé une boule de neige » ne dit pas sur qui, l'autre si"""
        if 'neige' not in (self.type or '').lower() or self.att_id is None or self.att_id != self.owner_id or self.id is None:
            return None
        # shortcut: le mail sans cible arrive souvent le premier ; Discord, prévenu aussitôt, peut rester sans cible
        d = datetime.timedelta(seconds=2)
        e = min(sg.db.session.query(battleEvent).filter(Event.owner_id == self.owner_id, Event.time.between(self.time - d, self.time + d), battleEvent.def_id.isnot(None), battleEvent.type == self.type), key=lambda e: (abs(e.time - self.time), abs(e.id - self.id)), default=None)
        return e and e.def_being

    @property
    def direction_texte(self):
        dirs = ' '.join(d for d in (self.dir_x, self.dir_y, self.dir_n) if d)
        if self.type == 'Pistage' and (dirs == 'sur zone' or (self.dir_for == 'juste à côté' and not dirs)):
            return ': même case'
        texte = ' '.join(d for d in (self.dir_for, dirs) if d)
        return (': %s' if self.type == 'Pistage' else '(%s)') % texte if texte else None

    # Potion ou parchemin pris par le trõll lui-même : deux mails, « Résultat » (affiché) et « Utiliser » (masqué, il n'ajoute que les PA)
    @property
    def sur_soi(self):
        if (self.type or '').startswith('Utilisation'):
            return re.search(r'Vous\s+avez\s+été\s+influencé', self.mail_body or '') is not None
        return self.att_id is None and self.def_id == self.owner_id and re.search(r'Résultat\s+(?:de\s+la\s+Potion|du\s+Parchemin)\s*$', self.mail_subject or '') is not None \
            and not re.search(r'effet\s+de\s+zone', self.capa_effet or '', re.I)   # une zone touche aussi ceux qui n'ont rien utilisé

    @property
    def autre_mail(self):
        """L'autre mail de la même prise, s'il est enregistré"""
        if not hasattr(self, '_autre_mail'):
            self._autre_mail = None
            m = re.search(r'(?:trésor|Potion|Parchemin)\s*:\s*(\[\d+\])', self.mail_body or '') if self.sur_soi and self.id is not None else None
            if m:
                d = datetime.timedelta(seconds=3)
                for e in sg.db.session.query(battleEvent).filter(Event.owner_id == self.owner_id, Event.time.between(self.time - d, self.time + d), Event.id != self.id):
                    if e.sur_soi and m.group(1) in (e.mail_body or '') and e.type.startswith('Utilisation') != self.type.startswith('Utilisation'):
                        self._autre_mail = e
        return self._autre_mail

    @property
    def pa_texte(self):
        if self.pa is None and self.autre_mail is not None and self.autre_mail.pa is not None:
            return '-%d' % self.autre_mail.pa if self.autre_mail.pa else '0'
        return super().pa_texte

    @property
    def vie_estimee(self):
        """Victime d'un piège : le mail ne donne pas les PV restants, ils viennent de la fiche du trõll (voir upsert_privates)"""
        return self.vie is not None and 'piège' in (self.type or '').lower() \
            and not re.search(r'(reste\s+actuellement|avez\s+maintenant)\s+\d+\s+points?\s+de\s+vie', self.mail_body or '', re.I)

    @property
    def poseur_texte(self):
        """Poseur du piège, seulement s'il partage ses événements avec la coterie qui lit (membres, donné par Notifier.stringify)"""
        p = self.lieu if self.att_id is None and self.lieu_id is not None and 'piège' in (self.type or '').lower() else None
        if not isinstance(p, Piege) or p.owner is None or p.owner_id not in (getattr(self, 'membres', None) or ()) \
                or (p.piege_type or '').lower() not in self.type.lower():
            return None
        return 'de ' + p.owner.nom_complet

    @property
    def vie_texte(self):
        """PV restants, avec le maximum s'il est connu (mail, sinon fiche du trõll) ; « ~ » : estimés"""
        if not self.str_vie:
            return None
        m, maxi = re.search(r'reste\s+actuellement\s+%s\s+points?\s+de\s+vie\s*\((\d+)\)' % self.vie, self.mail_body or ''), None
        if m:
            maxi = int(m.group(1))
        elif self.autre_id is None or self._percution:
            qui = self.owner_id if self.owner_id in (self.att_id, self.def_id) else self.def_id or self.att_id   # « Il vous reste… »
            t = sg.db.session.get(TrollPrivate, (qui, self.owner_id))
            maxi = t.pdv_max if t is not None else None
        vie = '~%s' % self.vie if self.vie_estimee else self.vie
        return '%s/%s' % (vie, maxi) if maxi and maxi >= int(self.vie) else vie   # le maximum a pu baisser depuis

    @property
    def lancer_texte(self):
        m = re.search(r'jet\s+de\s+lancer\s+de\s+\(?(\d+)\s*/\s*(\d+)', self.mail_body or '') if (self.type or '').startswith('Lancer de potion') and 'raté' in self.type else None
        return '%s/%s %%' % m.groups() if m else None

    @property
    def desc_texte(self):
        """capa_desc, avec les majuscules du mail pour une painthure (« Face de l'Ashashin »)"""
        if 'aléatoire' in (self.capa_desc or ''):
            return None   # ancien événement : voir en_tete_caracs
        m = re.search(re.escape(self.capa_desc), self.mail_body or '', re.I) if self.capa_desc and (self.type or '').startswith('Painthure') else None
        return m.group(0) if m else self.capa_desc

    @staticmethod
    def nettoie_effet(t, retraite=False):
        """Effet seul, quand l'expression du mail a aussi pris la suite du texte (retraite déclenchée, painthure vue par le peintre)"""
        m = re.search(r'bonus\s+suivants\s*:\s*(.+)$', t or '', re.S)
        if m:
            return m.group(1).strip()
        if re.match(r'\s*concentration\s+a\s+été', t or ''):
            return None
        if re.match(r"\s*vers\s+l", t or ''):
            m = re.search(r'a\s+pour\s+effet[^:]*:\s*(.*?)\s*(?:Pour\s+une\s+durée.*)?$', t, re.S)
            return (m.group(1) or None) if m else None if retraite else re.match(r"\s*(vers\s+l(?:e\s+|a\s+|.)\w+)", t).group(1)
        return t

    def _effet_utilise(self):
        """(effet, tours) d'un objet utilisé, d'après le mail, sinon d'après ce que l'on sait de ce trésor"""
        b = self.mail_body or ''
        m = re.search(r'effet\s+est\s+le\s+suivant\s*:\s*([^\n]+)', b)
        if m:
            imm = re.search(r'Effet\s+immédiat\s*:[^\n]+', b)
            d = re.search(r'Durée\s*:\s*(\d+)', m.group(1))
            return m.group(1) + (' | ' + imm.group(0) if imm and imm.group(0) not in m.group(1) else ''), int(d.group(1)) if d else None
        m = re.search(r'Le\s+Sortilège\s+([^\n]+?)\s+a\s+eu\s+l.effet[^:]*:\s*([^\n]+)(?:\s+Pour\s+une\s+durée\s+de\s+(\d+))?', b)   # Invention Extraordinaire
        if m:
            return '%s %s' % (m.group(1), m.group(2)), int(m.group(3)) if m.group(3) else None
        for motif, dit in ((r'se\s+volatilise', 'ratée, lampe détruite'), (r"n'avez\s+pas\s+réussi\s+à\s+\w+\s+votre\s+Lampe", 'ratée'), (r"n'avez\s+pas\s+réussi\s+à\s+Rappeler", 'rappel du familier raté'), (r'il\s+ne\s+se\s+passe\s+rien', 'ratée, aucun effet'), (r'Un\s+familier\s+\((\d+)\)\s+vient', 'familier (%s) apparu'), (r'réussi\s+à\s+rappeler\s+le\s+Familier', 'familier rappelé')):   # Lampe Géniale
            m = re.search(motif, b)
            if m:
                return dit % m.groups() if m.groups() else dit, None
        m = re.search(r'trésor\s*:\s*\[(\d+)\]', b)
        t = sg.db.session.get(TresorPrivate, (int(m.group(1)), self.owner_id)) if m else None
        return (t.effet if t is not None else None), None

    # Réaction du monstre insulté ; « . » à la place des lettres accentuées, que certains mails transférés ont perdues
    INSULTES = ((r"d.yeux\s+que\s+pour\s+vous", 'efficace'), (r'regard\s+de\s+celui-ci\s+se\s+porte\s+encore\s+sur\s+(.+?)\s*\.', 'énervé, mais vise %s'),
                (r'instinct\s+de\s+meute\s+ne\s+prend\s+pas', 'efficace, sauf instinct de meute'), (r'assez\s+courageux', "incertain, n'ose peut-être pas attaquer"),
                (r"pas\s+boug.\s+d.un\s+souffle", 'aucune réaction'), (r'incapable\s+de\s+localiser', 'ne localise aucun Trõll'),
                (r"risque\s+d..tre\s+sur\s+vous", "incertain, s'il attaque ce sera l'insulteur"), (r"risque\s+d..tre\s+sur\s+(.+?)\s*\.", "incertain, s'il attaque ce sera %s"), (r'insulte\s+est\s+sans\s+effet', 'sans effet'))

    @property
    def insulte_texte(self):
        if not (self.type or '').startswith('Insulte'):
            return None
        b = self.mail_body or ''
        dit = next((d % re.sub(r'un\s+autre\s+Tr.ll', 'un autre Trõll', m.group(1)) if '%s' in d else d for rx, d in self.INSULTES for m in [re.search(rx, b)] if m), None)
        return ', '.join(filter(None, (dit, camouflage_perdu(b)))) or None

    @property
    def aggro(self):
        """(monstre, trõll visé, nom, source) si le mail le dit, sinon None. Les pouvoirs, souvent de zone, ne disent rien."""
        if self.att_id is None or self.def_id is None:
            return None
        if Mob.is_mob(self.att_id):
            vise = (self.def_id, self.def_nom) if self.autre_id is None else (self.autre_id, self.autre_nom)   # autre : celui pour qui on s'est interposé
            frappe = re.search(r'D.fenseur\s+-\s+Attaque', self.mail_subject or '') and not Mob.is_mob(vise[0])
            return (self.att_id, *vise, 'frappe') if frappe else None
        dit = self.insulte_texte or ''
        if not Mob.is_mob(self.def_id):
            return None
        source = 'insulte ' + ''.join(re.findall(r'\(\d\)', self.type)[:1])
        if dit.startswith('efficace'):
            return self.def_id, self.att_id, self.att_nom, source + (', sauf instinct de meute' if 'meute' in dit else '')
        m = re.search(r"(?:mais vise|ce sera) (?:(l'insulteur)|(un autre Trõll)|(.+) \((\d+)\))", dit)
        if m is None:
            return None
        source += ", s'il attaque" if 'incertain' in dit else ''
        if m.group(2):
            return self.def_id, None, 'un autre Trõll que %s (%s)' % (self.att_nom, self.att_id), source
        return (self.def_id, self.att_id, self.att_nom, source) if m.group(1) else (self.def_id, int(m.group(4)), m.group(3), source)

    @property
    def marque(self):
        """Texte écrit sur le monstre par un Marquage réussi"""
        m = re.search(r"est\s+marqué\s+avec\s+'(.+)'", self.mail_body or '') if 'marquage' in (self.type or '').lower() else None
        return m and m.group(1)

    @property
    def effets_texte(self):
        """capa_effet pour l'affichage : (effets, durée, suite). La suite (zone, effet immédiat, nombre de cibles) vient après la durée, qui ne la concerne pas."""
        if self.insulte_texte:
            return self.insulte_texte, None, None
        if self.marque:
            return 'marque ' + self.marque, None, None
        type_ = (self.type or '').lower()
        effet, tours = self._effet_utilise() if type_.startswith('utilisation') or re.search(r'Résultat\s+(?:de\s+la\s+Potion|du\s+Parchemin)', self.mail_subject or '') else (self.nettoie_effet(self.capa_effet, self.dir_for == 'retraite'), self.capa_tour)
        parts = [re.sub(r'\s+%', '%', e.strip()) for e in (effet or '').split('|') if e.strip()]
        if 'aléatoire' in (self.capa_desc or ''):   # ancien événement : le nom de l'événement aléatoire avait remplacé l'effet
            parts = [e for e in parts if re.search(r'\d', e)]
            tours = tours if parts else None
        if type_.startswith('griffe'):   # « Venin Insidieux de 23 PV » ; le mail de la mort par venin ne donne ni effet ni durée
            parts = [re.sub(r'^(?:PV\s*:?\s*)?(\d+(?:\s*D\d+)?)(?:\s*PV)?$', r'PV : -\1', e) for e in parts]
            tours = tours if parts else None
        elif type_.startswith('accélération'):
            parts = ['DLA -%s min' % m.group(1) if m else e for e in parts for m in [re.search(r'(\d+)\s+minutes', e)]]
        elif type_.startswith('painthure'):
            parts = [re.sub(r'\b(Attaque|Esquive|Dégât|Régénération|Vue|Armure)s?\s+(?=[-+]\d)', lambda m: {'Dégât': 'Dégâts'}.get(m.group(1), m.group(1)) + ' : ', e) for e in parts]
        parts = [e for e in parts if re.search(r'\d', e) or sg.flatten(e) not in sg.flatten(self.type_texte or '')]   # « Potion de Pàïntûré : Pàïntûré »
        imm = [re.sub(r'^Effet\s+immédiat\s*:\s*', '', e) for e in parts if e.startswith('Effet immédiat')]
        zone_ = [e for e in parts if e.lower() == 'effet de zone']
        effets = [e for e in parts if not (tours and e.startswith('Durée')) and not e.startswith('Effet immédiat') and e not in zone_]
        if not effets and tours and not imm: effets, tours = ['Durée : %s tours' % tours], None
        if not effets: effets, imm, zone_ = zone_ + imm, [], []
        mouches = mouches_perdues(self.mail_body)
        if mouches:
            (imm if tours else effets).append(mouches)
        return ', '.join(effets) or None, tours, ', '.join(zone_ + imm) or None

    @property
    def butin_texte(self):
        """Ce que les monstres tués laissent au sol, additionné pour tout le mail : « 2 trésors + 3 centaines de GG »"""
        if getattr(self, '_butin', None):
            return self._butin
        n = {}
        for phrase in re.findall(r"(?:Il\s+a,?\s+de\s+plus,?|De\s+plus,\s+il\s+a)\s+laissé\s+tomber\s+([^\n.]+)", self.mail_body or ''):
            for nb, quoi in re.findall(r"\b(une?|\d+)\s+(trésor|centaine|poignée|GG)", phrase, re.I):
                n[quoi] = n.get(quoi, 0) + (int(nb) if nb.isdigit() else 1)
        if not n or not self.voliere or self.doublon:   # doublon : le butin du mail est déjà sur l'événement affiché
            return None
        return ' + '.join('%d %s%s' % (n[q], q, '' if q == 'GG' else ('s' if n[q] > 1 else '') + suite) for q, suite in (('trésor', ''), ('centaine', ' de GG'), ('poignée', ' de GG'), ('GG', '')) if q in n)

    # EFFETS DE ZONE ET BULLES : un mail, plusieurs événements en base, un seul affiché
    @property
    def cibles(self):
        """Cibles du mail si ce lanceur en a touché au moins deux, sinon liste vide."""
        if not hasattr(self, '_cibles'):
            c = zone.lire_cibles(self.mail_body, self.owner_id, self.owner_nom) if self.att_id is not None and self.att_id == self.owner_id else []
            self._cibles = c if len(c) > 1 else []
        return self._cibles

    @property
    def effets_bulle(self):
        """Bulle Magique ou Anti-Magie : [(RM, +100, 2), (MM, -100, 4)]"""
        return re.findall(r'\b(RM|MM)\s*:\s*([-+]\d+)\s*%.*?durée\s+de\s+(\d+)\s+tour', self.mail_body or '', re.S) if (self.type or '').startswith('Bulle') else []

    # Autres mails qui décrivent plusieurs actions : effet à la mort du monstre, deux pouvoirs, Abordement en chaîne, Anéantissement
    PLUSIEURS = re.compile(r'A\s+sa\s+mort,\s+il\s+déclenche|ABORDEMENT\s+EST\s+TERMIN|An.antissement\s+Magique|capacité\s+spéciale\s*:.*capacité\s+spéciale\s*:', re.S)

    @property
    def freres(self):
        """Tous les événements de ce mail, l'action principale d'abord, s'il y en a plusieurs ; sinon liste vide"""
        if not hasattr(self, '_freres'):
            f = []
            if self.id is not None and not self.cibles and not self.effets_bulle and self.PLUSIEURS.search(self.mail_body or ''):
                f = sg.db.session.query(battleEvent).filter(Event.owner_id == self.owner_id, Event.time == self.time, Event.mail_body == self.mail_body).order_by(Event.id).all()
            self._freres = f if len(f) > 1 else []
        return self._freres

    def ligne_seule(self, being_id):
        if self.freres:   # l'action principale n'est pas dans l'historique de ce trõll ou monstre
            return being_id not in (self.freres[0].att_id, self.freres[0].def_id, self.freres[0].autre_id)
        return self.def_id == being_id and bool(self.cibles)

    @property
    def doublon(self):
        """Déjà montré par un autre événement du même mail"""
        if self.freres:
            return self.id != self.freres[0].id
        if (self.type or '').startswith('Utilisation') and self.autre_mail is not None:
            return True
        if self.effets_bulle:
            return not (self.capa_effet or '').strip().startswith(self.effets_bulle[0][0])
        return bool(self.cibles) and self.def_id is not None and self.def_id != self.cibles[0]['id'] and any(c['id'] == self.def_id for c in self.cibles)

    # Propres à une cible : absents de la ligne commune
    PAR_CIBLE = ('def_id', 'def_nom', 'deg', 'pdv', 'vie', 'sr', 'resi', 'flag_resist', 'massacre', 'blessure', 'mail_body')

    @property
    def resume(self):
        """Événement jamais enregistré, pour afficher la première ligne ; None si cet événement s'affiche tel quel."""
        if self.doublon or not (self.cibles or self.effets_bulle or self.freres):
            return None
        if self.freres:
            return self   # sa ligne habituelle, puis la suite du mail
        r = battleEvent(**{c.key: getattr(self, c.key) for c in inspect(battleEvent).column_attrs if c.key not in self.PAR_CIBLE})
        r.att_being, r.type, r._butin = self.att_being, self.type_texte, self.butin_texte
        if self.effets_bulle:
            r.capa_effet, r.capa_tour = ', '.join('%s %s%% pour %s tours' % e for e in self.effets_bulle), None
            return r
        effet, tours = zone.entete(self.cibles)
        if 'Utiliser' in (self.mail_subject or ''):
            r.capa_effet = re.sub(r'\s*\|?\s*\d+ cibles.*$', '', self.capa_effet or '')
            d = re.search(r'Durée\s*:\s*(\d+)\s*tour', r.capa_effet)
            r.capa_tour = int(d.group(1)) if d else None
        else:
            r.capa_effet, r.capa_tour = effet, tours
        return r

    def _pouvoir_seul(self):
        """Pouvoir et effet, sans attaquant ni cible"""
        return sg.no.stringify(battleEvent(type=self.type, capa_effet=self.capa_effet, capa_tour=self.capa_tour, sr=self.sr, resi=self.resi,
                                           flag_resist=self.flag_resist, rm=self.rm), regroupe=False)

    @property
    def en_tete_caracs(self):
        """Pouvoir déclenché par le monstre en mourant, montré sur la ligne de l'attaque : le nom, et l'effet s'il est chiffré.
        Événement aléatoire, venu d'un tel pouvoir ou non : son nom. Balayage : cible mise à terre, ou qui l'était déjà."""
        terre = re.search(r'MIS . TERRE|(d.j. . terre)', self.mail_body or '') if 'balayage' in (self.type or '').lower() else None
        res = [] if terre is None else ['déjà à terre' if terre.group(1) else 'mis à terre']
        res += ['%s : %s' % (pouvoir or 'Évènement aléatoire', texte.replace(' : ', ', ', 1)) for pouvoir, _, _, texte in evenements(self.mail_body)]
        for e in self.freres[1:]:
            if self._a_la_mort(e):
                t = e._pouvoir_seul()
                if not e.capa_effet or 'aléatoire' in e.capa_effet:
                    t = re.split(r'\s*(?:,|:|\.(?=\s|$))', t)[0]
                    if any(r.startswith(t + ' :') for r in res):
                        continue
                res.append(re.sub(r'[()]', '', t))
        res.append(sortilege_texte(self.mail_body))
        return ' ; '.join(dict.fromkeys(filter(None, res))) or None

    def _a_la_mort(self, e):
        return (e.att_id, e.def_id) == (self.freres[0].def_id, self.freres[0].att_id)

    @property
    def cibles_texte(self):
        if self.freres:
            tete, lignes = self.freres[0], []
            vu = sg.no.stringify(tete, regroupe=False)
            for e in self.freres[1:]:
                if self._a_la_mort(e) or sg.no.stringify(e, regroupe=False) == vu:
                    continue   # voir en_tete_caracs ; ou même mail enregistré deux fois
                if (e.att_id, e.def_id) == (tete.att_id, tete.def_id):   # deux pouvoirs dans la même attaque : seulement le second
                    t = e._pouvoir_seul()
                else:
                    t = re.sub(r'^\d\d/\d\d/\d\d \S+ |\s*\bPA -?\d+|\s*Butin : .*$', '', sg.no.stringify(e, regroupe=False)).replace(' ()', '').replace(' )', ')')
                if '- ' + t not in lignes:
                    lignes.append('- ' + t)
            return '\n'.join(lignes)
        d = re.search(r'\n\s*(?:une?\s+)?([^\n]+?\(\d+\))\s+a\s+déclenché\s+votre', self.mail_body or '') if self.cibles else None
        return ('Déclenché par ' + d.group(1) + '\n' if d else '') + zone.texte(self.cibles, self.capa_effet if 'Utiliser' in (self.mail_subject or '') else None)

    @property
    def double_programmation(self):
        """Parade, retraite, contre-attaque ou interposition réussie au niveau 2 : deux actions programmées.
        « RATÉ au niveau 2, mais RÉUSSI à l'utiliser au niveau 1 » : une seule."""
        b = self.mail_body or ''
        return bool(re.match(r'(contre-attaque|retraite|parade|interposition)', self.type or '', re.I) and re.search(r'programmées?\s+avec\s+succès', b)
                    and re.search(r"RÉUSSI\s+à\s+(?:l'utiliser|utiliser\s+cette\s+compétence)\s+au\s+niveau\s+2", b))

    @property
    def type_texte(self):
        # « Lancer de potion (nom, propulsion réussie) » : le nom de la potion n'est que dans le texte du mail
        m = re.search(r'réussi\s+à\s+lancer\s+la\s+potion\s*:\s+(?:\[\d+\]\s+)?([^\n(]+?)\s*\(', self.mail_body or '') if (self.type or '').startswith('Lancer de potion') else None
        if m is None:
            t, b = self.type or '', self.mail_body or ''
            # Nom de la potion ou du parchemin avec ses majuscules (« Yeu'Ki'Pic »), perdues dans type
            nom = re.search(r'(?:de\s+la\s+Potion|du\s+Parchemin|utilisé\s+un\s+trésor)\s*:\s*\[\d+\]\s*([^\n]+?)\s*(?:\n|$)', b)
            if nom:
                t = re.sub(re.escape(nom.group(1)), lambda _: nom.group(1), t, flags=re.I)
            if self.sur_soi:
                t = re.sub(r'^Utilisation\s*:\s*', '', t)
            t = re.sub(r'^Contre-attaquer', 'Contre-attaque', t)
            if self.insulte_texte:   # la réaction du monstre est dans l'effet
                t = re.match(r'Insultes?(?:\s+\(\d\))?', t).group(0)
            if re.match(r'(contre-attaque|retraite|parade|interposition)\b', t, re.I) and 'programm' not in t and re.search(r'programmées?\s+avec\s+succès', b):
                t = t.strip() + ' programmée'
            if self.double_programmation:
                t = 'Double ' + t[0].lower() + t[1:]
            return t
        base, _, detail = self.type.partition(' (')
        return '%s (%s%s)' % (base, m.group(1), ', ' + detail.rstrip(')') if detail else '')

    @property
    def autre_texte(self):
        if self.autre_being is None:
            return None
        if self._percution:
            return None if self.att_being is None else 'suite au lancé de ' + self.att_being.nom_complet
        return "s'interposant pour " + self.autre_being.nom_complet

    @property
    def projectile_texte(self):
        """Mail du lanceur, après les PV de la cible : « (cible DEG 43 ARM 16) PV -38 (projeté DEG 47 ARM 9) ».
        capa_effet porte ce que subit la créature lancée : « PV -38 | DEG 47 | ARM 9 »."""
        if not self.lanceur_percution or not self.capa_effet:
            return None
        pv, *reste = self.capa_effet.split(' | ')
        cible = ['cible'] + ['%s %s' % (n, v) for n, v in (('DEG', self.deg), ('ARM', self.arm)) if v is not None]
        return '(%s) %s (%s)' % (' '.join(cible), pv, ' '.join(['projeté'] + reste))

    # Déjà donnés par projectile_texte dans le mail du lanceur
    @property
    def deg_texte(self):
        return None if self.projectile_texte else self.deg

    @property
    def arm_texte(self):
        return None if self.projectile_texte else self.arm

    def cout_pa(self, capa):
        """Coût de l'action quand le mail ne le dit pas (mails d'attaque) ; None si l'action est payée ailleurs."""
        t, sujet, corps = (self.action_annulee or self.type or '').lower(), self.mail_subject or '', self.mail_body or ''
        if (self.def_id if self.att_id is None and self.action_annulee else self.att_id) != self.owner_id or not re.search(r'\]\s*(Attaquant|Compétence\s*:)', sujet):
            return None   # effet reçu, piège déclenché…
        if t.startswith(('contre-attaqu', 'percution', 'programmation')):
            return None   # payés à la programmation, ou par la Saisie
        if re.search(r'Votre\s+(?!première)\S+\s+Attaque\s*Vous', corps):
            return None   # 2e attaque et suivantes (Frénésie, Rotobaffe) : payées avec la première
        if t == 'attaquer':
            return 4
        nom = {'saisie': 'Lancer de Créatures', 'charge': 'Charger'}.get(t)
        capa = MetaCapa.find_by_name(nom) if nom else capa
        return capa.pa if capa is not None else None

    @hybrid_property
    def esquive(self):
        if self.type == 'Prendre un portail': return False
        if all(attr is not None for attr in [self.att, self.esq]):
            return int(self.esq) >= int(self.att)
        elif all(attr is not None for attr in [self.destab, self.stab]):
            return int(self.stab) >= int(self.destab)
        return False

    @hybrid_property
    def critique(self):
        if self.type == 'Prendre un portail': return False
        if all(attr is not None for attr in [self.att, self.esq]):
            return int(self.att) > int(self.esq) * 2
        elif all(attr is not None for attr in [self.att, self.ref]):
            return int(self.att) > int(self.ref)
        elif all(attr is not None for attr in [self.destab, self.stab]):
            return int(self.destab) > int(self.stab) * 2
        return False

    @hybrid_property
    def resist(self):
        if self.flag_resist:
            return True
        elif all(attr is not None for attr in [self.sr, self.resi]):
            return int(self.resi) <= int(self.sr)
        return False

    @hybrid_property
    def mort(self):
        return self.vie is not None and int(self.vie) <= 0

    @hybrid_property
    def str_mort(self):
        if not self.mort:
            return ''
        return 'MORT (Massacre)' if self.massacre else 'MORT'

    @hybrid_property
    def tresor_private(self):
        return sg.db.session.get(TresorPrivate, (self.tresor_id, self.owner_id))

    @hybrid_property
    def tresor_damaged(self):
        if self.type in ['Machouillage']:
            return self.tresor_private
        return None

    @hybrid_property
    def subtype(self):
        subtype = ''
        subtype += ' critique' if self.critique else ''
        subtype += ' résisté(e)' if self.resist else ''
        subtype += ' esquivé(e)' if self.esquive else ''
        subtype += ' parfaitement' if self.esquive_parfaite else ''
        subtype += ' paré(e)' if self.parade else ''
        return subtype.strip()

    # Associations
    att_being = relationship('Being', primaryjoin='battleEvent.att_id == Being.id')
    def_being = relationship('Being', primaryjoin='battleEvent.def_id == Being.id')
    autre_being = relationship('Being', primaryjoin='battleEvent.autre_id == Being.id')
    lieu = relationship('Lieu', primaryjoin='battleEvent.lieu_id == Lieu.id')
    tresor = relationship('Tresor', primaryjoin='battleEvent.tresor_id == Tresor.id')
    champi = relationship('Champi', primaryjoin='battleEvent.champi_id == Champi.id')
    capa_meta = relationship('MetaCapa', primaryjoin='battleEvent.capa_meta_id == MetaCapa.id')

    # SQL Table Mapping
    __tablename__ = 'event_battle'
    __mapper_args__ = {
        'polymorphic_identity': 'Combat',
        'inherit_condition': id == Event.id
    }

    # Additional build logics
    def build(self):
        super().build()
        if self.type and 'Painthure' in self.type:
            self.objets = self.lire_objets(self.mail_body)   # encre et agent fixant
        # Fix the message to the owner of a follower whose a Troll (same or other) acts on
        if self.type is not None and hasattr(self, 'def_nom') and self.def_nom is not None and ((not hasattr(self, 'def_id')) or self.def_id is None):
            #sg.logger.info('type self.def_nom : %s' % type(self.def_nom))
            m = re.match(r'\s*(?P<nom>.+)\s+\((?P<id>\d+)\)', self.def_nom)
            if m:
                self.def_nom = m['nom']
                self.def_id = m['id']
        # Fix att/def_being
        fix_id = self.follower_id if hasattr(self, 'follower_id') else self.owner_id
        fix_nom = self.follower_nom if hasattr(self, 'follower_nom') else self.owner_nom
        # Paralysie : « malus dû à la paralysie de 142D3 min pour ses deux prochains tours »
        if getattr(self, 'paralysie', None):
            self.capa_effet = 'TOUR +%s min' % re.sub(r'\s+', '', self.paralysie)
            self.capa_tour = {'un': 1, 'deux': 2, 'trois': 3, 'quatre': 4, 'cinq': 5}.get(str(self.paralysie_tours).lower(), getattr(self, 'capa_tour', None))
        if getattr(self, 'piege_soi', None):   # « - Vous avez été victime du piège » : le poseur, victime de son propre piège
            self.att_id, self.att_nom = self.def_id, self.def_nom = fix_id, fix_nom
        if self.att_id is None and self.def_id is None:
            if hasattr(self, 'flag_def') and self.flag_def is not None:
                self.def_id, self.def_nom = fix_id, fix_nom
            else:
                self.att_id, self.att_nom = fix_id, fix_nom
        elif self.att_id is not None and self.def_id is None and (self.att_id != fix_id or hasattr(self, 'flag_ldp')):
            self.def_id, self.def_nom = fix_id, fix_nom
        elif self.att_id is None and self.def_id is not None and (self.def_id != fix_id or hasattr(self, 'flag_ldp')):
            self.att_id, self.att_nom = fix_id, fix_nom
        if self.autre_id is not None and self.type is not None and 'interposition' in self.type.lower():
            self.type = 'Attaque'
        # Add tag in the mob name if Marquage
        if self.type is not None and 'marquage' in self.type.lower() and hasattr(self, 'tag') and self.tag is not None:
            self.def_nom += ' ' + self.tag
        # If the event is a duplicata for capabilities of monsters triggered at death, reverse it instead of doing the following
        if hasattr(self, 'capa_dead') and self.capa_dead is not None:
            self.build_reverse()
            return
        # Fix BAM/BUM
        if self.type is not None and 'bulle' in self.type.lower() and self.capa_effet is not None:
            self.capa_effet = ' ' + re.sub(r'sera\s+égale\s+à\s+', '', self.capa_effet)
            if hasattr(self, 'capa_desc') and self.capa_desc is not None:
                self.capa_desc = 'Portail ' + ('d\'arrivée ' if 'arrivant' in self.capa_desc else 'de départ ') + self.capa_desc.split(' ')[0]
        # Fix Baroufle
        if self.type is not None and 'baroufle' in self.type.lower():
            for r,v in [(r'(E|e)ffet\s+(I|i)mm(é|e)diat\s*\:(.*?)(;|\n|$)', r'\4'),
                        (r'-.*?quelque\s+chose\s+de\s+magique.*?(;|\n|$)', ''),
                        (r'-.*?(donne\s+envie\s+de\s+danser|Vous\s+dansez).*?(;|\n|$)', ''),
                        (r'(\:\s*de)', '')]:
                self.capa_effet = re.sub(r, v, self.capa_effet)
            self.capa_effet = re.sub(r'-', '', self.capa_effet, count=1)
            self.capa_effet = re.sub(r'\n\s*-', ' ;', self.capa_effet)
            if hasattr(self, 'flag_baroufle_portee') and self.flag_baroufle_portee is not None:
                self.capa_effet += ('' if self.capa_effet == '' else ' ;') + ' Portée +1'
            if hasattr(self, 'flag_baroufle_sssrileur') and self.flag_baroufle_sssrileur is not None:
                self.capa_effet += ('' if self.capa_effet == '' else ' ;') + ' Rend visible'
            if hasattr(self, 'flag_baroufle_ytseukayndof') and self.flag_baroufle_ytseukayndof is not None:
                self.capa_effet += ('' if self.capa_effet == '' else ' ;') + ' BM magiques'
            if hasattr(self, 'flag_baroufle_ghimighimighimi') and self.flag_baroufle_ghimighimighimi is not None:
                self.capa_effet += ('' if self.capa_effet == '' else ' ;') + ' Autobaroufle'
        # Fix Dressage
        if self.type is not None and 'dressage' in self.type.lower():
            if hasattr(self, 'flag_dressage_nok_hit') and self.flag_dressage_nok_hit is not None:
                self.type += ' impossible (effrayé)'
            if hasattr(self, 'flag_dressage_nok_sr') and self.flag_dressage_nok_sr is not None:
                self.type += ' sans effet (inquiet)'
            if hasattr(self, 'flag_dressage_nok_mouchoo') and self.flag_dressage_nok_mouchoo is not None:
                self.type += ' impossible (non mouché)'
            if hasattr(self, 'flag_dressage_start') and self.flag_dressage_start is not None:
                self.type += ' démarré'
            if hasattr(self, 'flag_dressage_almost_ok') and self.flag_dressage_almost_ok is not None:
                self.type += ' bientôt terminé'
            if hasattr(self, 'flag_dressage_ok') and self.flag_dressage_ok is not None:
                self.type += ' terminé'
        # Fix Camouflage effect for PM
        if hasattr(self, 'flag_camou') and self.flag_camou is not None:
            camou = re.sub(r'(est|a\s+été)\s+', '', self.flag_camou.capitalize())
            self.capa_effet = camou if self.capa_effet is None else self.capa_effet + ' ; ' + camou
        # Fix snoring of monsters
        if self.type == 'ronfle':
            self.type = 'Ronflements'
        # Fix treasure eating
        if self.type == 'mangé':
            self.type = 'Machouillage'
        # Fix ejection
        if self.type in ('a éjecté', 'projection'):   # le second : type lu dans le sujet, si le texte change
            self.type = 'Ejection'
        # Fix smoking by monsters
        if self.type == 'enfumé':
            self.type = 'Enfumage'
        # Fix interposition
        if self.type is not None and 'interposer' in self.type.lower():
            self.type = 'Interposition'
        if self.type is not None and re.search(r'^Lancer\s+une\s+Boule', self.type):   # mail du lanceur : même nom que celui de la cible
            self.type = 'Lancer de Boule de Neige'
        # Fix attraction and expulsion from monsters
        if self.type in ('a attiré', 'attraction', 'assomme', 'assommage'):
            self.type = 'Attraction' if self.type.startswith('a a') or self.type == 'attraction' else 'Assommage'
            etourdi = re.search(r'êtes\s+(un\s+peu\s+)?étourdi', self.mail_body or '')
            if etourdi:
                self.capa_effet = 'un peu étourdi' if etourdi.group(1) else 'étourdi'
        if self.type == 'expulsé':
            self.type = 'Expulsion'
        # Fix GDS
        if self.type is not None and 'Griffe' in self.type and not self.esquive and (not hasattr(self, 'capa_tour') or self.capa_tour is None):
            self.capa_tour = 1
        # Fix HE & Insulte
        if hasattr(self, 'flag_he_insulte') and self.flag_he_insulte is not None:
            if hasattr(self, 'comp_niv') and self.comp_niv is not None:
                self.type += ' (' + self.comp_niv + ')'
            if hasattr(self, 'flag_insulte_nok') and self.flag_insulte_nok is not None:
                self.type += ' inefficace'
            elif hasattr(self, 'flag_insulte_meh') and self.flag_insulte_meh is not None:
                self.type += ' à l\'effet incertain'
            elif hasattr(self, 'flag_insulte_meute') and self.flag_insulte_meute is not None:
                self.type += ' incertaine due à l\'instinct de meute'
            elif not hasattr(self, 'flag_resist') or self.flag_resist is None:
                self.type += ' efficace'
        # Fix CA
        if hasattr(self, 'ca') and self.ca is not None:
            self.type = 'Contre-Attaque'
        # Fix Charge
        if self.type is not None and 'Charger' in self.type:
            self.type = self.type.replace('Charger', 'Charge')
        # Fix planned Parade if necessary
        if self.type is not None and 'Parer' in self.type:
            self.type = self.type.replace('Parer', 'Parade')
        # Fix Mouchoo
        if self.type is not None and 'mouches' in self.type:
            self.type = self.type.replace('mouches', 'Vol de mouches')
        # Fix tracking and retreat
        if hasattr(self, 'direction') and self.direction is not None:
            if 'orhykan' in self.direction.lower(): self.dir_x = 'X+'
            if 'oxhykan' in self.direction.lower(): self.dir_x = 'X-'
            if 'nohrdikan' in self.direction.lower(): self.dir_y = 'Y+'
            if 'mydikan' in self.direction.lower(): self.dir_y = 'Y-'
            if 'haut' in self.direction.lower(): self.dir_n = 'N+'
            if 'bas' in self.direction.lower(): self.dir_n = 'N-'
        # coord saut TP
        if hasattr(self, 'x0') and hasattr(self, 'x1') and hasattr(self, 'y0') and hasattr(self, 'y1') and hasattr(self, 'n0') and hasattr(self, 'n1'):
            self.capa_effet = 'de [%s, %s, %s] vers [%s, %s, %s]' % (self.x0, self.y0, self.n0, self.x1, self.y1, self.n1)
        if hasattr(self, 'flag_pistage_hors') and self.flag_pistage_hors is not None:
            self.dir_x = 'hors de portée'
        if hasattr(self, 'flag_pistage_zone') and self.flag_pistage_zone is not None:
            self.dir_x = 'sur zone'
        # coord destination TP avec VL
        if hasattr(self, 'destTP'):
            self.capa_effet = 'vers [%s] de ' % (self.destTP)
        # Fix capa
        if hasattr(self, 'capa_effet') and self.capa_effet is not None:
            self.capa_effet = re.sub(r'\|$', ' ', self.capa_effet).strip()
            if self.type is not None and 'métabolisme' in self.type:
                self.capa_effet = '-' + self.capa_effet
                if hasattr(self, 'dla') and self.dla is not None:
                    self.capa_effet += '; DLA ' + self.dla
        if hasattr(self, 'capa_desc') and self.capa_desc is not None:
            self.capa_desc = re.sub(r'\s+', ' ', self.capa_desc).strip().capitalize()
        # Ultimate attempt to have a type
        if self.type is None and hasattr(self, 'capa_desc') and self.capa_desc is not None:
            self.type = self.capa_desc
        if self.type is not None and self.capa_desc is not None:
            if self.type.strip().capitalize() != self.capa_desc.strip().capitalize() and self.type.startswith('Attaque'):
                self.type = re.sub('Attaque', self.capa_desc, self.type)
                self.capa_desc = None
            elif self.type.strip().capitalize() == self.capa_desc.strip().capitalize():
                self.capa_desc = None
        # Add suffix for planned actions
        if hasattr(self, 'prog') and self.prog is not None:
            self.type += ' ' + self.prog
        # Fix the type
        self.type = self.type.replace('\r', '').replace('\n', ' ').strip().capitalize()
        self.type = re.sub(r'critique|résistée?|mortel(le)?|esquivée?|parfaitement', '', self.type)
        # « Effet immédiat : PV : +3 D3 » écrit sous l'effet principal d'une potion ou d'un parchemin
        if getattr(self, 'effet_immediat', None) and self.capa_effet:
            self.capa_effet = ('%s | %s' % (self.capa_effet.strip(), self.effet_immediat.strip()))[:250]
        self.capa_effet = self.nettoie_effet(self.capa_effet, getattr(self, 'dir_for', None) == 'retraite')
        # Fix LDP
        if hasattr(self, 'flag_ldp') and self.flag_ldp is not None:
            if hasattr(self, 'type_potion') and self.type_potion is not None:
                self.type = self.type.replace('potion', self.type_potion)
                self.type = self.type.replace('Lancer', 'Lancé')
        if hasattr(self, 'flag_ldp_rate') and self.flag_ldp_rate is not None:
            self.type += ' raté'
        # Handles the container
        if hasattr(self, 'flag_propulseur_nok') and self.flag_propulseur_nok is not None:
            self.type += " (propulsion ratée)"
        elif hasattr(self, 'flag_propulseur_ok') and self.flag_propulseur_ok is not None:
            self.type += " (propulsion réussie)"
        # Plusieurs cibles : « EFFET REDUIT » n'est pas rattaché à la sienne dans la liste ; résisté si jet ≤ seuil, comme MountyHall
        if getattr(self, 'resi', None) is not None and getattr(self, 'sr', None) is not None:
            self.flag_resist = int(self.resi) <= int(self.sr)
        # Handle the flags
        if hasattr(self, 'flag_resist_att_mag'):
            # Roule 24/06/2026 garder flag_resist_att_mag pour la Trombe mentale. Est-ce que ça devrait être le cas pour tous les poubvoir ?
            self.flag_resist = self.flag_resist_att_mag is not None and (not hasattr(self, 'capa_effet') or self.capa_effet is None or self.type == 'Trombe mentale')
        if hasattr(self, 'flag_resist'):
            self.flag_resist = self.flag_resist is not None and self.flag_resist != False
        if hasattr(self, 'flag_dead') and self.flag_dead is not None: self.vie = 0
        if hasattr(self, 'flag_dead_mult') and self.flag_dead_mult is not None: self.vie = 0
        if hasattr(self, 'massacre') and self.massacre is not None: self.massacre = True
        self.lire_annulation()

    def lire_annulation(self):
        """« Votre attaque a été interrompue » : pas de jets. Si c'est par un piège, les dégâts sont pour l'attaquant, pas pour la cible."""
        if not re.search(r'attaque\s+a\s+été\s+interrompue', self.mail_body or '') or 'annulé' in self.type:
            return
        self.type = self.type.strip() + (' annulé' if re.match('projectile|coup', self.type, re.I) else ' annulée')
        piege = PIEGE.search(self.mail_body)
        if piege and self.att_id is not None and str(self.att_id) == str(self.owner_id):
            cible = re.sub(r"^(?:une?|d'une?|l[ea])\s+", '', self.def_nom or '', flags=re.I)
            self.type = ('%s (%s sur %s)' % (piege.group(1).strip().capitalize(), self.type[0].lower() + self.type[1:], cible))[:250]
            self.att_id, self.att_nom, self.def_id, self.def_nom = None, None, self.att_id, self.att_nom

    @property
    def action_annulee(self):
        """Nom de l'attaque annulée (« Charge »), None sinon"""
        m = re.match(r'(?:Piège[^(]*\()?(.+?) annulée?(?: sur |$)', self.type or '')
        return m.group(1).capitalize() if m else None

    # Mails qui ne donnent qu'un événement, même si une expression y trouve plusieurs résultats
    ONE_EVENT_PER_MAIL = ('build_prog2', 'build_percussion', 'build_utiliser')

    # « Programmer deux actions » : un seul événement « Programmation : action et action »
    def build_percussion(self):
        """Lancer de Créature : un lanceur saisit une créature (autre) et la lance sur une cible (def).
        Trois mails : celui du lanceur, celui de la cible percutée, celui de la créature lancée.
        Un seul événement par mail : le découpage générique en faisait deux (deux lignes de dégâts)."""
        b = self.mail_body or ''
        lance = re.search(r'avez\s+lancé\s+(.+?)\s+\((\d+)\)\s+sur\s+(.+?)\s+\((\d+)\)', b)
        percute = re.search(r'(?:Le\s+Trõll\s+)?([^\n]+?)\s+\((\d+)\)\s+a\s+saisi\s+(.+?)\s+\((\d+)\)\s+pour\s+(?:vous|l[ea])\s+percuter', b)
        projete = re.search(r'(?:Le\s+Trõll\s+)?([^\n]+?)\s+\((\d+)\)\s+(?:vous\s+a|l.a)\s+lancé\s+sur\s+(.+?)\s+\((\d+)\)', b)
        self.type = 'Percution'
        nettoie = lambda n: re.sub(r"^(?:l[ea]\s+Trõll|une?|l[ea]|l')\s*", '', n.strip())   # « le Trõll X », « une Créature » → nom seul
        if lance:
            self.att_id, self.att_nom = self.owner_id, self.owner_nom
            self.autre_nom, self.autre_id, self.def_nom, self.def_id = lance.groups()
            self.autre_nom, self.def_nom = nettoie(self.autre_nom), nettoie(self.def_nom)
            jet = re.search(r'jet\s+de\s+Lancer\s+est\s+de\s*:\s*(\d+)', b)
            self.att = jet.group(1) if jet else None
            cible = re.search(r'Et\s+sur\s+[^\n]+?\(\d+\)\s*:\s*Vous\s+lui\s+avez\s+infligé\s+(\d+)\s+points?\s+de\s+dégâts?\.?(?:\s*\n[^\n]*?ne\s+perdra\s+que\s+(\d+)\s+points?\s+de\s+vie)?', b)
            self.deg, self.pdv = cible.groups() if cible else (None, None)   # PV perdus : donnés seulement si l'armure protège
            self.vie = None
            proj = re.search(r'a\s+subi\s+(\d+)\s+points?\s+de\s+dégâts?\.?(?:\s*\n[^\n]*?ne\s+perdra\s+que\s+(\d+)\s+points?\s+de\s+vie)?', b)
            if proj:
                deg, pv = proj.groups()
                # sans armure, les dégâts sont les PV perdus
                self.capa_effet = 'PV -%s | DEG %s' % (pv or deg, deg) + (' | ARM %d' % (int(deg) - int(pv)) if pv else '')
        elif percute:
            self.att_nom, self.att_id, self.autre_nom, self.autre_id = percute.groups()
            self.att_nom, self.autre_nom = nettoie(self.att_nom), nettoie(self.autre_nom)
            self.def_id, self.def_nom = self.owner_id, self.owner_nom
        elif projete:
            self.att_nom, self.att_id, self.autre_nom, self.autre_id = projete.groups()
            self.att_nom, self.autre_nom = nettoie(self.att_nom), nettoie(self.autre_nom)
            self.def_id, self.def_nom = self.owner_id, self.owner_nom
        suivant = re.search(r'Suivant\s*:\s*(.+?)\s+\((\d+)\)\s*-', self.mail_subject or '')
        if suivant:   # mail au propriétaire : c'est son suivant qui est blessé, pas lui
            self.def_nom, self.def_id = suivant.groups()
        self.build()

    def build_shamaner(self):
        """Remède préparé pour un trõll (ou pour soi) : « remède contre pétrification, trombe mentale avec Bolet Péteur Salé, sans effet »"""
        b = self.mail_body or ''
        self.att_id, self.att_nom = self.owner_id, self.owner_nom
        if str(self.def_id) == str(self.owner_id):
            self.def_id = self.def_nom = None
        self.build()
        m = re.search(r'remède\s+contre\s+les\s+pouvoirs\s*:\s*(.+?)\s+à\s+partir\s+du\s+champignon\s+\[\d+\]\s*([^\n]+?)\s*\n', b, re.S)
        if m:
            nul = re.search(r'remède\s+est\s+sans\s+effet', b)
            self.capa_effet = 'remède contre %s avec %s%s' % (m.group(1).replace('etourd', 'étourd'), m.group(2), ', sans effet' if nul else '')

    def build_prog2(self):
        body = self.mail_body or ''
        actions = []
        for part in re.split(r"Résultat de l'action\s*:", body)[1:]:
            m = re.search(r"Votre action \(([^)]+?)\d?\) a été programmée avec succès", part)
            if m is None:
                continue
            a = m.group(1).strip()
            a = {'Parer': 'Parade', "S'interposer": 'Interposition'}.get(a, a)
            cible = re.search(r'protéger votre cible\s*:\s*(.+?\(\d+\))', part)
            actions.append(a + (' pour ' + cible.group(1) if cible else ''))
        self.type = ('Programmation : ' + ' et '.join(actions) if actions else 'Programmation ratée')[:250]
        self.att_id, self.att_nom = self.owner_id, getattr(self, 'owner_nom', None)
        self.def_id = self.def_nom = self.autre_id = self.autre_nom = self.capa_effet = None

    def build_utiliser(self):
        """Potion ou parchemin utilisé : un seul événement, même pour un effet de zone (des dizaines de cibles)."""
        b = self.mail_body or ''
        tresor = re.search(r'avez\s+utilisé\s+un\s+trésor\s*:\s*\[\d+\]\s*([^\n]+)', b)
        cibles = re.findall(r'-\s*(?:Vous\s+avez|([^\n]+?)\s+\((\d+)\)\s+a)\s+été\s+(influencé|tué)', b)
        self.type = tresor.group(1).strip() if tresor else self.type
        self.def_id = self.def_nom = None
        self.build()
        self.att_id, self.att_nom, self.vie = self.owner_id, self.owner_nom, None
        if len(cibles) == 1 and cibles[0][1]:
            self.def_nom, self.def_id = re.sub(r'^une?\s+', '', cibles[0][0]), cibles[0][1]
            self.vie = 0 if cibles[0][2] == 'tué' else None
        else:
            self.capa_tour = None   # pas un bonus du lanceur : la fiche du trõll ne doit pas le compter
            if len(cibles) < 2:   # sur soi : le mail « Résultat » donne déjà l'effet. Sans cible : objet spécial (Lampe Géniale…)
                self.type, self.capa_effet = ('Utilisation : ' + self.type)[:250], None

    def build_caverne(self):
        # Piège fixe de donjon, sans auteur ; la victime est le trõll du sujet (« … dans votre caverne par X (id) »)
        c, body = sg.regex['caverne'], self.mail_body or ''
        m = re.search(c['type'], body)
        self.type = next((g for g in m.groups() if g), 'Piège').strip().capitalize() if m else 'Piège de caverne'
        self.build()
        self.att_id = self.att_nom = None
        effets = [x.expand(r) for p, r in c['effets'] for x in [re.search(p, body)] if x]
        self.capa_effet = ' '.join(effets) or None
        d = re.search(c['duree'], body)
        self.capa_tour = int(d.group(1)) if d and effets else None

    def build_reverse(self):
        # Zero out everything not needed
        ATTR_TO_KEEP = ['time', 'type', 'owner_id', 'owner_nom', 'att_id', 'att_nom', 'def_id', 'def_nom', 'mh_type', 'sciz_type', 'mail_subject', 'mail_body']
        ATTRS_TO_DELETE = []
        for attr in vars(self):
            if not attr.startswith('_') and not attr.startswith('capa_dead') and attr not in ATTR_TO_KEEP:
                ATTRS_TO_DELETE.append(attr)
        for attr in ATTRS_TO_DELETE:
            delattr(self, attr)
        # Invert things
        tmp_id, tmp_nom = self.att_id, self.att_nom
        self.att_id, self.att_nom = self.def_id, self.def_nom
        self.def_id, self.def_nom = tmp_id, tmp_nom
        if hasattr(self, 'capa_dead_desc') and self.capa_dead_desc is not None:
            self.type = re.sub(r'\s+', ' ', self.capa_dead_desc).strip()
            self.type = re.sub('la Bénédiction', 'Bénédiction', self.type) # Delete the prefix for Coccicruelle
            if 'substance visqueuse et corrosive' in self.type: # Delete the prefix for Essaim
                self.type = 'Explosion visqueuse et corrosive'
        if hasattr(self, 'capa_dead_effet') and self.capa_dead_effet is not None:
            self.capa_effet = re.sub(r'\s+', ' ', self.capa_dead_effet).strip().capitalize()
        if hasattr(self, 'capa_dead_subdesc') and self.capa_dead_subdesc is not None:
            self.capa_dead_subdesc = re.sub(r'\s+', ' ', self.capa_dead_subdesc).strip().capitalize()
            if not hasattr(self, 'capa_dead_effet') or self.capa_dead_effet is None:
                self.capa_effet = self.capa_dead_subdesc
            else:
                self.type += ' (' + self.capa_dead_subdesc + ')'
        if hasattr(self, 'capa_dead_tour') and self.capa_dead_tour is not None:
            self.capa_tour = self.capa_dead_tour
        if hasattr(self, 'capa_dead_sr') and self.capa_dead_sr is not None:
            self.sr = self.capa_dead_sr
        if hasattr(self, 'capa_dead_resi') and self.capa_dead_resi is not None:
            self.resi = self.capa_dead_resi
        if hasattr(self, 'capa_dead_resist'):
            self.flag_resist = self.capa_dead_resist is not None

    ICONES = (('Charge', 'charge.svg'), ('Frénésie', 'frenesie.svg'), ('Balayage', 'balayage.svg'), ('Rotobaffe', 'rotobaffe.svg'), ('Parade', 'parade.svg'), ('Contre-attaqu', 'parade.svg'), ('Interposition', 'parade.svg'),
              ('Rafale psychique', 'rafale-psychique.svg'), ('Siphon des âmes', 'siphon-des-ames.svg'), ('Griffe du sorcier', 'griffe-du-sorcier.svg'), ('Faiblesse passagère', 'faiblesse-passagere.svg'),
              ('Augmentation de l´attaque', 'augmentation-attaque.svg'), ('Augmentation de l´esquive', 'augmentation-esquive.svg'), ('Augmentation des dégâts', 'augmentation-degats.svg'),
              ('Abordement', 'abordement.svg'), ('Bulle magique', 'bulle-magique.svg'), ('Bulle anti-magie', 'bulle-anti-magie.svg'), ('Lampe géniale', 'lampe-geniale.svg'), ('Invention extraordinaire', 'invention-extraordinaire.svg'))

    def icon(self):
        if (self.mort and self.def_id == self.owner_id) or any(c['mort'] and c['id'] == self.owner_id for c in self.cibles):
            return 'tombe.svg'   # le trõll du destinataire est mort
        if self.mort or any(c['mort'] for c in self.cibles):
            return 'skull.svg'
        return self.icon_action()

    def icons(self):
        """Pour Discord : une cible tuée garde l'icône de l'action, suivie du crâne."""
        i = self.icon()
        return [self.icon_action(), i] if i == 'skull.svg' else [i]

    def icon_action(self):
        if 'Accélération' in self.type:
            return 'heart.svg'
        if 'Hurlement' in self.type:
            return 'scream.svg'
        if 'Insulte' in self.type:
            return 'profanity.svg'
        if 'Pistage' in self.type:
            return 'foot-print.svg'
        if 'Marquage' in self.type:
            return 'nib.svg'
        if 'Vue troublée' in self.type:
            return 'blind.svg'
        if 'Voir le caché' in self.type:
            return 'crystal-ball.svg'
        if 'Hypnotisme' in self.type:
            return 'hypnosis.svg'
        if 'Armure ethérée' in self.type:
            return 'armor.svg'
        if 'Vision accrue' in self.type:
            return 'binoculars.svg'
        if self.type.startswith('Retraite'):
            return 'retraite.svg'
        if any(w in self.type for w in [' programmée', 'Programmation', 'Protection']):
            return 'stopwatch.svg'
        if any(w in self.type for w in ['Explosion', 'Piège à feu']):
            return 'explosion.svg'
        if any(w in self.type for w in ['Glue', 'Piège à glue']):
            return 'glue.svg'
        if any(w in self.type for w in ['Camouflage', 'Invisibilité']):
            return 'invisible-man.svg'
        if 'Vision lointaine' in self.type:
            return 'telescope.svg'
        if 'Vampirisme' in self.type:
            return 'vampire.svg'
        if 'Sacrifice' in self.type:
            return 'blood-drop.svg'
        if 'Lévitation' in self.type:
            return 'levitation.svg'
        if 'Ronflements' in self.type:
            return 'dreaming.svg'
        if 'Résultat de la Potion' in (self.mail_subject or ''):
            return 'flask.svg'
        if 'Résultat du Parchemin' in (self.mail_subject or ''):
            return 'scroll.svg'
        if 'boule de neige' in self.type.lower():
            return 'boule-de-neige.svg'
        if 'Lancer de potion' in self.type:
            return 'lancer-de-potion.svg'
        if any(w in self.type for w in ['Lancer', 'Dover', 'conserve', 'Baume de', 'Dower', 'Sinne', 'Sang de', 'Elixir', 'Essence', 'Extrait', 'Jus de', 'Conserve', 'Métomol', 'Potion ', 'Pufpuff', 'Toxine', 'Voï\'pu\'rin', 'Zet crakdedand']):
            return 'flask.svg'
        if any(w in self.type for w in ['Idée ', 'Plan ', 'Rune ', 'Traité ', 'Yeu\'ki\'pic']):
            return 'scroll.svg'
        if 'Baroufle' in self.type:
            return 'mandolin.svg'
        if 'Régénération accrue' in self.type:
            return 'pills.svg'
        if 'Flash' in self.type:
            return 'light-bulb.svg'
        if 'Painthure' in self.type:
            return 'painthure.svg'
        if 'butoir' in self.type:
            return 'mace.svg'
        if 'Dressage' in self.type:
            return 'medal.svg'
        if 'Mélange' in self.type:
            return 'cauldron.svg'
        if 'Botte' in self.type:
            return 'fencing.svg'
        if 'Projectile' in self.type:
            return 'fireball.svg'
        icone = next((i for nom, i in self.ICONES if nom in self.type), None)
        if icone is not None:
            return icone
        if self.def_id is None:
            return 'pickaxe-wand-icon.svg'
        if self.att_id is not None and len(str(self.att_id)) > 6:
            return 'shield.svg'
        return 'fight-icon.svg'


def vue_du_mail(body):
    """Vue donnée par le mail de Vision lointaine ou de Voir le caché à distance, au format du SP Vue2 (« #DEBUT MONSTRES », « id;nom;x;y;n »…)"""
    body = body or ''
    out = []
    centre = re.search(r'Zone centrale ciblée : X = (-?\d+) \| Y = (-?\d+) \| N = (-?\d+)\s*\[(\d+)\]\s*([^\n]+)', body)   # lieu sur la case visée (cachette…)
    for titre, section in (('TRÕLLS', 'TROLLS'), ('MONSTRES', 'MONSTRES'), ('TRÉSORS', 'TRESORS'), ('CHAMPIGNONS', 'CHAMPIGNONS'), ('LIEUX', 'LIEUX')):
        lignes = {}
        bloc = re.search(r'^\s*%s\s*\n(.*?)(?=^\s*[A-ZÕÉ]{5,}\s*$|^\s*Cette action|\Z)' % titre, body, re.M | re.S)
        for m in re.finditer(r'^[ \t]*\d+(?:\|\s*\S+)?[ \t]+(\d+)[ \t]+(.+?)[ \t]+(-?\d+)[ \t]+(-?\d+)[ \t]+(-?\d+)[ \t\r]*$', bloc.group(1) if bloc else '', re.M):
            nom = re.sub(r'\s*\[(?:Lévite|à terre)\]|\s*\U0001F6CE.*', '', m[2]).replace(';', ',').strip()   # états du monstre, services du lieu
            lignes[m[1]] = [m[1]] + ([] if section == 'TROLLS' else [nom]) + [m[3], m[4], m[5]]
        if section == 'LIEUX' and centre:
            lignes[centre[4]] = [centre[4], centre[5].replace(';', ',').strip(), centre[1], centre[2], centre[3]]
        if lignes: out += ['#DEBUT ' + section] + [';'.join(l) for l in lignes.values()] + ['#FIN ' + section]
    return out


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(battleEvent, 'before_insert')
def upsert_targetted_beings(mapper, connection, target):
    # Beings (un nom absent, mail sans texte lisible par exemple, ne doit pas effacer le nom connu)
    objs = []
    for role in ('att', 'def', 'autre'):
        bid, nom = getattr(target, role + '_id'), getattr(target, role + '_nom')
        if bid is None:
            continue
        if nom is not None:
            nom = re.sub(r'\s+', ' ', nom).strip()
            setattr(target, role + '_nom', nom)
        obj = {'id': bid}
        if nom:
            obj['nom'] = nom
        objs.append((obj, role == 'def' and target.vie is not None and int(target.vie) <= 0))
    for obj, mort in objs:
        if Being.is_mob(obj['id']):
            sg.db.upsert(Mob(mort=mort, **obj))
        else:
            sg.db.upsert(Troll(**obj))
        if mort:   # écho de chasse terminé ; effacé, car un mail en retard peut remettre « mort » à faux
            connection.execute(sql('delete from sciz.echo_proie where mob_id = :m'), {'m': obj['id']})
    # Treasure
    if target.tresor_id is not None:
        if target.tresor_nom is not None:
            target.tresor_nom = re.sub(r'\s+', ' ', target.tresor_nom).strip()
        tresor = sg.db.session.get(Tresor, target.tresor_id)
        if tresor is None:
            tresor = Tresor(id=target.tresor_id)
            sg.db.upsert(tresor)


@event.listens_for(battleEvent, 'before_insert')
def mark_old_piege_destroyed_and_link(mapper, connection, target):
    # If a battle event is of trap type its a trigger (a creation is a cp event)
    if ('piège' in target.type.lower() or 'piege' in target.type.lower()) and 'caverne' not in (target.mail_subject or ''):   # piège fixe de donjon : jamais détruit
        # FIXME: don't destroy the trap if levitating?
        if target.pos_x is None: return
        # un piège posé après ce déclenchement, au même endroit, n'est pas concerné
        pieges = sg.db.session.query(Piege).filter(and_(Piege.pos_x == target.pos_x,
                                                       Piege.pos_y == target.pos_y,
                                                       Piege.pos_n == target.pos_n,
                                                       (Piege.creation_datetime.is_(None)) | (Piege.creation_datetime <= target.time))).all()
        for piege in pieges:
            if piege.destroyed:   # déjà détruit : le même déclenchement, lu dans le mail d'une autre victime ou du poseur ?
                minute = datetime.timedelta(minutes=1)
                if sg.db.session.query(battleEvent.id).filter(battleEvent.lieu_id == piege.id, Event.time.between(target.time - minute, target.time + minute)).first():
                    target.lieu_id = piege.id
                continue
            target.lieu_id = piege.id
            piege.destroyed = True
            sg.db.upsert(piege)
        retirer_pieges(target.pos_x, target.pos_y, target.pos_n, target.time)


@event.listens_for(battleEvent, 'before_insert')
def upsert_privates(mapper, connection, target):
    # Beings
    beings = [target.att_id, target.def_id, target.autre_id]
    beings = list(filter(lambda x : x is not None, beings))
    for being in beings:
        if Mob.is_mob(being):
            mob_private = sg.db.session.get(MobPrivate, (being, target.owner_id))
            if mob_private is None: mob_private = MobPrivate(mob_id=being, viewer_id=target.owner_id)
            if target.aggro and target.aggro[0] == being: mob_private.noter_aggro(target.time, *target.aggro[1:])
            sg.touch(mob_private, target.time, target.owner_id)
            sg.db.upsert(mob_private)
        else:
            troll_private = sg.db.session.get(TrollPrivate, (being, target.owner_id))
            if troll_private is None: troll_private = TrollPrivate(troll_id=being, viewer_id=target.owner_id)
            sg.touch(troll_private, target.time, target.owner_id)
            sg.db.upsert(troll_private)
    # Treasure
    if target.tresor_id is not None:
        tresor_private = sg.db.session.get(TresorPrivate, (target.tresor_id, target.owner_id))
        if tresor_private is None and target.tresor_nom is not None:
            tresor_private = TresorPrivate(tresor_id=target.tresor_id, viewer_id=target.owner_id)
            tresor_private.nom = target.tresor_nom
            sg.touch(tresor_private, target.time, target.owner_id)   # appris par ce trõll (voir TresorPrivate.appris)
            sg.db.upsert(tresor_private)


# Combats au contact (même case) : attaquant et cible partagent leur position
# Actions d'un trõll sur une cible de sa case (pas le Projectile magique ni les attaques à distance)
CONTACT = ('Attaquer', 'Attaque précise', 'Coup de butoir', 'Botte secrète', 'Frénésie', 'Rotobaffe', 'Fracassage',
           'Balayage', 'Vampirisme', 'Siphon des âmes', 'Griffe du sorcier', 'Rafale', 'Explosion', 'Hypnotisme',
           'Faiblesse passagère', "Sortilège d'obsidienne", 'Paralysie', 'Contre-attaqu', 'Roulade')   # « Contre-attaqu » : début commun de « Contre-attaquer » et « Contre-attaque »
# Actions où le trõll arrive sur la case de sa cible (niveau compris, l'Abordement pouvant descendre d'un niveau)
ARRIVEE = ('Charge', 'Abordement')


def _private(being_id, viewer_id):
    cls, key = (MobPrivate, 'mob_id') if Mob.is_mob(being_id) else (TrollPrivate, 'troll_id')
    return sg.db.session.get(cls, (being_id, viewer_id)) or cls(**{key: being_id, 'viewer_id': viewer_id})


def _sync(a, b, at, with_):
    # même case au moment de l'action (at) : la position la plus récente des deux donne celle de l'autre, avec sa date.
    # La source doit dater d'avant l'action : vue après, elle a pu bouger (mail ancien retraité).
    # (une date sans position, comme celle d'un appel SP4, ne compte pas)
    quand = lambda p: p.last_seen_at if p.pos_x is not None and p.last_seen_at is not None else datetime.datetime.min
    src, dst = (a, b) if quand(a) >= quand(b) else (b, a)
    if quand(src) > quand(dst) and quand(src) <= at:
        _place(dst, (src.pos_x, src.pos_y, src.pos_n), src.last_seen_at, src.last_seen_by, with_)


def _place(p, pos, at, by, with_):
    p.pos_x, p.pos_y, p.pos_n = pos
    p.last_seen_at, p.last_seen_by, p.last_seen_with = at, by, with_
    sg.db.upsert(p)


@event.listens_for(battleEvent, 'before_insert')
def deduce_positions(mapper, connection, target):
    t = target.type or ''
    if 'piège' in t.lower():
        # victime d'un piège : sur la case du piège au moment du déclenchement
        if target.def_id is not None and target.pos_x is not None:
            p = _private(target.def_id, target.owner_id)
            if p.pos_x is None or p.last_seen_at is None or p.last_seen_at < target.time:
                _place(p, (target.pos_x, target.pos_y, target.pos_n), target.time, target.owner_id, 'Piège')
        return
    if target.att_id is None or target.def_id is None or 'programm' in t.lower() or 'distance' in t.lower() or target.action_annulee:
        return
    a, d = _private(target.att_id, target.owner_id), _private(target.def_id, target.owner_id)
    # interposition exécutée : celui qui s'interpose (défenseur) finit sur la case de la cible défendue
    if target.autre_id is not None:
        _sync(d, _private(target.autre_id, target.owner_id), target.time, 'Interposition')
    # attaque parée : la Parade ne se fait qu'au contact, même face à un monstre
    if target.par is not None:
        _sync(a, d, target.time, 'Combat')
        return
    # sinon, un trõll qui agit sur un monstre ou un autre trõll (un monstre peut attaquer à distance sans que le mail le dise)
    if Mob.is_mob(target.att_id):
        return
    if t.startswith(ARRIVEE):
        # sa position d'avant ne vaut plus : il est sur la case de sa cible au moment de l'action
        if d.pos_x is not None and d.last_seen_at is not None and d.last_seen_at <= target.time and (a.pos_x is None or a.last_seen_at is None or a.last_seen_at <= target.time):   # <= : dans un Abordement en chaîne, la dernière cible l'emporte
            _place(a, (d.pos_x, d.pos_y, d.pos_n), target.time, target.owner_id, t.split()[0])
        return
    if not t.startswith(CONTACT):
        return
    _sync(a, d, target.time, 'Combat')
    # Roulade : lancée depuis la case de la cible, elle fait quitter cette case ; le mail donne la case d'arrivée
    if t.startswith('Roulade') and target.pos_x is not None and (a.pos_x is None or a.last_seen_at is None or a.last_seen_at < target.time):
        _place(a, (target.pos_x, target.pos_y, target.pos_n), target.time, target.owner_id, 'Roulade')


@event.listens_for(battleEvent, 'before_insert')
def play(mapper, connection, target):
    t = target.type.lower()
    # Generic
    if 'neige' in t:
        target.capa_effet = 'DLA : +1 minute'
        target.capa_tour = 1
    # Dressage finished
    if 'dressage terminé' in t:
        dm = sg.db.session.get(MobPrivate, (target.def_id, target.owner_id))
        dm.owner_id = target.owner_id
        sg.db.upsert(dm)
    # Link metacapa
    # Programmation de deux actions : le coût en PA vient du mail, pas d'une compétence
    capa = None if t.startswith('programmation') else MetaCapa.find_by_name(target.action_annulee or target.type)
    if capa is not None:
        target.capa_meta_id = capa.id
    du_mail = target.pa is not None
    if not du_mail:
        target.pa = target.cout_pa(capa)
    # Attacker is a troll
    if target.att_id is not None and not Being.is_mob(target.att_id):
        at = sg.db.session.get(TrollPrivate, (target.att_id, target.owner_id))
        # Événement plus ancien que la fiche (mail retraité) : le bloc complète l'événement, mais sur une copie jetable
        stale = at.is_stale(target.time)
        if stale:
            at = TrollPrivate(troll_id=at.troll_id, viewer_id=at.viewer_id, pa=at.pa, pdv=at.pdv, fatigue=at.fatigue,
                              base_mm_min=at.base_mm_min, base_mm_max=at.base_mm_max)
        if at.pa is None:
            at.pa = 0
        if target.pa is not None and not t.startswith('programmation'):
            at.pa = max(0, int(at.pa) - int(target.pa))   # coût lu dans le mail, sinon celui de la compétence
        elif target.att_id == target.owner_id:
            pass   # son propre mail, sans coût : action déjà payée (contre-attaque, effet sur une cible…)
        elif capa is not None:
            at.pa = max(0, int(at.pa) - int(capa.pa))
        elif 'normale' in t:
            at.pa = max(0, int(at.pa) - 4)
        if 'propulsion réussie' in t and not du_mail:
            at.pa += 1
        if target.blessure is not None and at.pdv is not None and int(target.blessure) > 0:
            at.pdv = max(0, int(at.pdv) - int(target.blessure))
        if target.soin is not None and 'sacrifice' not in t and at.pdv is not None and int(target.soin) > 0:
            at.pdv = int(at.pdv) + int(target.soin)
        if target.vie is not None and int(target.vie) > 0 and (target.blessure is not None or target.def_id is None or Being.is_mob(target.def_id)):
            at.pdv = int(target.vie)
        if target.fatigue is not None and int(target.fatigue) > 0:
            fatigue = at.fatigue if at.fatigue is not None else 0
            at.fatigue = min(127, int(fatigue) + int(target.fatigue))
        if target.mm is not None and int(target.mm) > 0:
            at.base_mm_min = (at.base_mm_min if at.base_mm_min is not None else 0) + int(target.mm)
            at.base_mm_max = (at.base_mm_max if at.base_mm_max is not None else 0) + int(target.mm)
        if target.att_id == target.owner_id and (not target.cibles or str(target.def_id) == str(target.cibles[0]['id'])):   # une seule fois par mail
            subir_evenements(at, target.mail_body)
        at.invisible = 'invisibilité' in t
        at.camouflage = 'camouflage' in t
        at.levite = 'lévitation' in t
        if t.startswith('programmation'):
            eff = target.type
            for attr, mot in (('nb_parade_prog', 'Parade'), ('nb_ctr_att_prog', 'Contre-Attaque'), ('nb_retraite_prog', 'Retraite')):
                if eff.count(mot):
                    setattr(at, attr, eff.count(mot))
            dirs = re.findall(r'Retraite (vers .+?)(?=\s+et\s+|$)', eff)
            if dirs:
                at.dir_retraite_prog = ', '.join(dirs)[:50]
            cout = re.search(r'coûté (\d+) PA', target.mail_body or '')
            if cout:
                at.pa = max(0, int(at.pa) - int(cout.group(1)))
        if 'retraite programmée' in t:
            at.nb_retraite_prog = 2 if target.double_programmation else 1
            if target.capa_effet and target.capa_effet.startswith('vers'):
                at.dir_retraite_prog = target.capa_effet[:50]
        if 'contre-attaque programmée' in t:
            at.nb_ctr_att_prog = 2 if target.double_programmation else 1
        if 'parade programmée' in t:
            at.nb_parade_prog = 2 if target.double_programmation else 1
        # Update the event
        if 'hypnotisme' in t and at.base_esq_min is not None:
            dim = math.trunc(at.base_esq_min * 1.5) if not target.resist else math.trunc(at.base_esq_min / 3)
            target.capa_effet = f'ESQ -{dim}D6'
        if 'siphon' in t and target.capa_effet is not None:
            target.capa_effet = f'ATT -{target.capa_effet}'
            target.capa_tour = 1 if target.resist else 2
        if 'rafale' in t and target.capa_effet is not None:
            target.capa_effet = f'REG -{target.capa_effet}'
            target.capa_tour = 1 if target.resist else 2
        if 'métabolisme' in t:
            match = re.search('DLA (.+)', target.capa_effet)
            if match is not None:
                at.next_dla = datetime.datetime.strptime(match.group(1), '%d/%m/%Y  %H:%M:%S')
        if not stale:
            sg.db.upsert(at)
    # Defenser is a troll
    if target.def_id is not None and not Being.is_mob(target.def_id):
        dt = sg.db.session.get(TrollPrivate, (target.def_id, target.owner_id))
    # Événement plus ancien que la fiche (mail retraité) : la fiche du défenseur ne bouge pas
    if target.def_id is not None and not Being.is_mob(target.def_id) and not dt.is_stale(target.time):
        if target.soin is not None and dt.pdv is not None and 'sacrifice' not in t and int(target.soin) > 0:
            dt.pdv = dt.pdv + int(target.soin)
        if target.pdv is not None and dt.pdv is not None and int(target.pdv) > 0:
            dt.pdv = max(0, int(dt.pdv) - int(target.pdv))
            dt.nb_att_sub = (dt.nb_att_sub if dt.nb_att_sub is not None else 0) + 1
            dt.course = False
        if target.def_id == target.owner_id:   # « votre course s'interrompt » : parchemin, saisie… sans perte de PV lue
            suivre_course(dt, target.mail_body)
        if target.vie is not None and int(target.vie) > 0 and (target.blessure is None or target.att_id is None or Being.is_mob(target.att_id)):
            dt.pdv = int(target.vie)
        if 'piège' in t and target.pdv is None and target.vie is None and target.deg is not None and dt.pdv is not None:   # le mail d'un piège ne donne que les dégâts
            dt.pdv = max(0, int(dt.pdv) - int(target.deg))
            if target.def_id == target.owner_id and dt.pdv > 0:
                target.vie = dt.pdv   # voir vie_estimee
        if target.fatigue is not None and int(target.fatigue) > 0 and (target.att_id is None or Being.is_mob(target.att_id)):
            fatigue = dt.fatigue if dt.fatigue is not None else 0
            dt.fatigue = min(127, fatigue + int(target.fatigue))
        if target.rm is not None and int(target.rm) > 0:
            dt.base_rm_min = (dt.base_rm_min if dt.base_rm_min is not None else 0) + int(target.rm)
            dt.base_rm_max = (dt.base_rm_max if dt.base_rm_max is not None else 0) + int(target.rm)
        if target.att_id is None and target.action_annulee and target.pa and dt.pa is not None:   # attaque annulée par un piège : payée quand même
            dt.pa = max(0, int(dt.pa) - int(target.pa))
        dt.immobile = 'glue' in t
        dt.terre = 'balayage' in t and not target.esquive
        sg.db.upsert(dt)


@event.listens_for(battleEvent, 'after_insert')
def store_vision_lointaine(mapper, connection, target):
    t = target.type or ''
    vlc = t.startswith('Voir le caché en ')   # à distance : le mail donne la vue, éléments cachés compris
    if not vlc and not t.startswith('Vision lointaine'):
        return
    try:
        MhCaller.store_vue(target.owner_id, vue_du_mail(target.mail_body), target.time, 'VLC' if vlc else 'VL')
    except Exception as e:   # la vue est un complément : l'événement est gardé
        sg.logger.error('%s de %s non enregistrée' % (t, target.owner_id), exc_info=True)


@event.listens_for(battleEvent, 'after_insert')
def link_follower(mapper, connection, target):
    beings = [target.att_id, target.def_id, target.autre_id]
    if not any(target.owner_id == being_id for being_id in beings):
        # Owner of the event is not any of the being involved, event is related to a follower
        # Since follower are mobs and no mob can hurt another mob: find the unique mob being involved
        # If several mobs, then either we messed up or MH changed the rules
        followers = list(filter(lambda x : x is not None and Mob.is_mob(x), beings))
        if len(followers) == 1:
            follower = sg.db.session.get(MobPrivate, (followers[0], target.owner_id))
            if follower is not None:
                follower.owner_id = target.owner_id
                sg.db.upsert(follower)


