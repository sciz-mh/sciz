#!/usr/bin/env python
# -*- coding: utf-8 -*-

# IMPORTS
from classes.being_troll import Troll
from classes.tresor import Tresor
from sqlalchemy import event, Column, Integer, String, Text, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
import datetime, re
import modules.globals as sg


# MAIL À AFFICHER : sans l'en-tête d'un transfert (« TR : », avec l'adresse du joueur) ni le pied de page
MAIL_TETE = re.compile(r'=+\s*MOUNTYHALL\s+-\s+La\s+Terre')
MAIL_PIED = re.compile(r'(\n[^\n]*\*{20,})\s*(?:Vous\s+avez\s+configur|Le\s+Site\s*:).*', re.S)   # pas la première ligne d'étoiles : elle précède souvent le contenu


def mail_lisible(body):
    """Le mail de MountyHall seul, tel qu'on le montre. Celui en base ne change pas"""
    if not body:
        return body
    m = MAIL_TETE.search(body)
    texte = MAIL_PIED.sub(r'\1', body[m.start():] if m else body)
    return re.sub(r'\s*\n[^\S\n]*\n[^\S\n]*(?=\n)(?:[^\S\n]*\n)+', '\n\n', texte)   # une seule ligne vide de suite


# ÉVÉNEMENT ALÉATOIRE (Chute, Glissade, Bien Reposé…), possible dans tout mail d'action
EVENEMENT = re.compile(r'(?:déclenche\s*:\s*(?:la\s+|le\s+|l.)?([^:\n]+?)\s*:\s*)?Un\s+.v.nement\s+al.atoire[^:\n]*:\s*([^\n(]+?)\s*\([^)\n]*\)\s*([^\n]*)')
EVENEMENT_EFFETS = (
    ('N', -1, r'(\d+)\s+niveaux?\s+plus\s+bas'),
    ('PV', -1, r'(?:perdez|perdre|inflige|blessure\s+de)\s+(\d+)\s+points?\s+de\s+(?:vie|d.g.ts)'),
    ('PV', 1, r'regagnez\s+(\d+)\s+points?\s+de\s+vie'),
    ('ATT', 1, r'gagne[rz][^.]*?(\d+)\s+points?\s+en\s+attaque'), ('ESQ', 1, r'gagne[rz][^.]*?(\d+)\s+points?\s+en\s+esquive'),
    ('ATT', -1, r'(?:malus|perdez)[^.]*?(\d+)\s+points?\s+en\s+attaque'), ('ESQ', -1, r'(?:malus|perdez)[^.]*?(\d+)\s+points?\s+en\s+esquive'),
    ('REG', 1, r'r.g.n.rer\s+(\d+)\s+points?\s+de\s+vie'), ('REG', -1, r'votre\s+r.g.n.ration\s+de\s+(\d+)'),
    ('VUE', -1, r'vue\s+(?:est\s+diminu.e\s+provisoirement\s+)?de\s+(\d+)'),
    ('FAT', -1, r'(?:r.cup.rer\s+temporairement|fatigue\s+est\s+r.duite\s+temporairement\s+de)\s+(\d+)'), ('FAT', 1, r'fatigue\s+augmente\s+temporairement\s+de\s+(\d+)'),
    ('CONC', -1, r'perdu\s+(\d+)\s*%\s+de\s+concentration'),
    ('PA', 1, r"gagner\s+(\d+)\s+points?\s+d.action"),
)


def evenements(body):
    """[(pouvoir qui l'a déclenché ou None, nom, {carac: ±n}, texte)] des événements aléatoires d'un mail"""
    res = []
    for pouvoir, nom, texte in EVENEMENT.findall(body or ''):
        effets = {k: signe * int(m.group(1)) for k, signe, rx in EVENEMENT_EFFETS for m in [re.search(rx, texte, re.I)] if m and int(m.group(1))}
        dit = ' '.join('%s %+d%s' % (k, v, '%' if k == 'CONC' else '') for k, v in effets.items())
        if re.search(r"plusieurs\s+points?\s+d.action", texte, re.I):
            dit = 'plusieurs PA'
        res.append((pouvoir or None, nom, effets, nom + (' : ' + dit if dit else '')))
    return res


PIEGE = re.compile(r'avez\s+déclenché\s+un\s+(Piège\s+à\s+[^.\n]+)')


def mouches_perdues(body):
    """« MOUCHES -5 » : potion d'Eau, Capture tentaculaire, déplacement dans un lac"""
    m = re.search(r'Vous\s+venez\s+de\s+perdre\s+(une?|\d+)\s+de\s+vos\s+mouches', body or '')
    return 'MOUCHES -' + (m.group(1) if m.group(1).isdigit() else '1') if m else None


def camouflage_perdu(body):
    """« De plus, vous avez perdu votre camouflage » → « camouflage perdu »"""
    m = re.search(r'vous\s+avez\s+perdu\s+votre\s+(camouflage|invisibilit.)', body or '')
    return ('camouflage perdu' if m.group(1) == 'camouflage' else 'invisibilité perdue') if m else None


def piege_texte(body):
    """Piège déclenché en entrant dans une Zone Piégée (déplacement, portail) : « Piège à Feu : PV -30 RM +1 »"""
    m = PIEGE.search(body or '')
    if not m:
        return None
    d = re.search(r'vous\s+a\s+infligé\s+(\d+)\s+points?\s+de\s+dégâts', body)
    g = re.search(r'vous\s+a\s+(englué|immobilisé)e?\s+pour\s+(\d+)\s+tours?', body)
    r = re.search(r'augmenté\s+votre\s+Résistance\s+Magique\s+de\s+(\d+)', body)
    dits = (['PV -' + d.group(1)] if d else []) + (['%s/%sT' % g.groups()] if g else []) + (['RM +' + r.group(1)] if r else [])
    return m.group(1) + (' : ' + ' '.join(dits) if dits else '')


def sortilege_texte(body):
    """Sortilège lancé grâce à une rune ou un ogham : « Ogham 32,3%, 23 usages », « Sortilège appris », « Sortilège perdu »"""
    body, dits = body or '', []
    if re.search(r'Vous\s+avez\s+appris\s+ce\s+sortil.ge', body):
        dits.append('Sortilège appris')
    if re.search(r'Vous\s+perdez\s+la\s+possibilit.\s+de\s+lancer\s+ce\s+sortil.ge', body):
        dits.append('Sortilège perdu')
    m = re.search(r'Il\s+vous\s+reste\s+(\d+)\s+usages?\s+de\s+cet(?:te)?\s+(ogham|rune)(\s+avec\s+bonus)?', body)
    a = re.search(r'Votre\s+apprentissage\s+est\s+maintenant\s+.\s+([\d.]+)\s*%', body)
    if m or a:
        dits.append((m.group(2).capitalize() if m else 'Ogham') + (' %s%%' % ('%.1f' % float(a.group(1))).replace('.0', '').replace('.', ',') if a else '')
                    + (', %s usage%s%s' % (m.group(1), 's' if int(m.group(1)) > 1 else '', ' avec bonus' if m.group(3) else '') if m else ''))
    return ' ; '.join(dits) or None


# MODE COURSE : ce que dit un mail du destinataire
COURSE_REUSSIE = re.compile(r'gardez\s+le\s+rythme\s+de\s+course')            # PA économisés
COURSE_RATEE = re.compile(r'êtes\s+un\s+peu\s+à\s+la\s+tra[iî]ne')              # en course, mais sans économie de PA
COURSE_FINIE = re.compile(r"votre\s+course\s+s.(?:arrête|interrompt|est\s+arrêtée)")   # frappe, chute, parchemin…


def suivre_course(troll_private, body):
    """État « En course » de la fiche. L'arrêt l'emporte : un DE peut dire qu'on court, puis qu'une chute arrête la course."""
    if COURSE_FINIE.search(body or ''):
        troll_private.course = False
    elif COURSE_REUSSIE.search(body or '') or COURSE_RATEE.search(body or ''):
        troll_private.course = True


def subir_evenements(troll_private, body, position=True):
    """Effets sur la fiche. position=False si le mail donne la position après coup (déplacement). Une glissade en plein combat reste inconnue : le mail ne dit pas où."""
    evs = evenements(body)
    vie = re.search(r'Il\s+vous\s+reste\s+actuellement\s+(\d+)\s+points?\s+de\s+vie', body or '')
    if vie and (evs or PIEGE.search(body)):
        troll_private.pdv = int(vie.group(1))
    for _, _, effets, _ in evs:
        if not vie and 'PV' in effets and troll_private.pdv is not None:
            troll_private.pdv = max(0, int(troll_private.pdv) + effets['PV'])
        for k, attr in (('FAT', 'fatigue'), ('CONC', 'base_concentration'), ('PA', 'pa')):
            if k in effets and getattr(troll_private, attr) is not None:
                setattr(troll_private, attr, max(0, int(getattr(troll_private, attr)) + effets[k]))
        if position and 'N' in effets and troll_private.pos_n is not None:
            troll_private.pos_n = int(troll_private.pos_n) + effets['N']
    suivre_course(troll_private, body)


# CLASS DEFINITION
class Event(sg.sqlalchemybase):

    # Constructor is handled by SqlAlchemy, do not override

    # Unique identifier
    id = Column(Integer, primary_key=True, autoincrement=True)
    # Owner Troll ID
    owner_id = Column(Integer, ForeignKey('being_troll.id'))
    # Owner Troll name
    owner_nom = Column(String(150))
    # Objets utilisés par l'action (composants d'artisanat : grattage, painthure, mélange…)
    objets = Column(String(500))
    # Datetime
    time = Column(DateTime())
    # Type of event (from MH)
    mh_type = Column(String(50))
    # Type of event (from SCIZ)
    sciz_type = Column(String(50))
    # Mail subject
    mail_subject = Column(String(250))
    # Mail body
    mail_body = Column(Text)
    # RM gain
    rm = Column(Integer)
    # MM gain
    mm = Column(Integer)
    # XP gain
    px = Column(Integer)
    # Tiredness loss
    fatigue = Column(Integer)

    # Associations
    owner = relationship('Troll', primaryjoin='Event.owner_id == Troll.id', viewonly=True)
    #owner_private_troll = relationship('TrollPrivate', primaryjoin='and_(Event.owner_id == TrollPrivate.troll_id, Event.owner_id = TrollPrivate.viewer_id)')

    # SQL Table Mapping
    __tablename__ = 'event'
    # Indexes created by hand in production, declared here for new installs (same names)
    __table_args__ = (
        Index('event_time_idx', 'time'),
        # Volière: latest events of a member (classes/coterie.py, get_events)
        Index('event_owner_time', 'owner_id', 'time', 'id'),
        # Volière filtered by type: latest events of a member for one type
        Index('event_owner_type_time', 'owner_id', 'sciz_type', 'time', 'id'),
    )
    __mapper_args__ = {
        'polymorphic_identity': 'Evénement',
        'polymorphic_on': sciz_type,
    }

    @property
    def pa_texte(self):
        """PA dépensés par l'action : « -2 », « 0 »"""
        pa = getattr(self, 'pa', None)
        return None if pa is None else '-%s' % pa if int(pa) else '0'

    @property
    def en_tete_caracs(self):
        """Ajouté par Notifier.stringify en tête des caractéristiques, pour tout le mail"""
        return sortilege_texte(self.mail_body)

    @property
    def arret_course(self):
        """Ajouté par Notifier.stringify après en_tete_caracs"""
        return 'course arrêtée' if COURSE_FINIE.search(self.mail_body or '') else None

    def ligne_seule(self, being_id):
        """Dans l'historique de ce trõll ou monstre : afficher sa ligne à lui plutôt que le texte groupé du mail"""
        return False

    # Additional build logic
    def build(self):
        if type(self.time) is str:
            self.time = datetime.datetime.strptime(self.time, '%d/%m/%Y  %H:%M:%S')
        if getattr(self, 'pa_zero', None) and hasattr(type(self), 'pa'):
            self.pa = 0   # « Cette action ne vous a coûté aucun PA »

    def lire_objets(self, body):
        """« Nom (id) ×n, … » des objets utilisés (remplit self.tresors_detruits), d'après la section objets de sciz_regex.yaml (None si aucun).
        Appelé seulement par les actions d'artisanat : les lignes « - [id] nom » sont trop génériques pour tous les mails."""
        self.tresors_detruits = set()
        if not body:
            return None
        vus = {}
        for cle, rx in (sg.regex.get('objets') or {}).items():
            for m in re.finditer(rx, body):
                nom, tid = re.sub(r'\s+', ' ', m.group('nom')).strip(), m.groupdict().get('id')
                k = '%s (%s)' % (nom, tid) if tid else nom
                vus[k] = vus.get(k, 0) + 1
                if tid and cle.endswith('_detruit'):
                    self.tresors_detruits.add(int(tid))
        return ', '.join(k + (' ×%d' % n if n > 1 else '') for k, n in vus.items())[:500] or None

    def icon(self):
        return 'sciz-logo-quarter.png'

    def icons(self):
        return [self.icon()]


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(Event, 'before_insert', propagate=True)
def upsert_event_owner(mapper, connection, target):
    owner_troll = sg.db.session.get(Troll, target.owner_id)
    if owner_troll is None:
        troll = Troll(id=target.owner_id, nom=target.owner_nom)
        sg.db.upsert(troll)
    elif target.owner_nom is None:
        target.owner_nom = owner_troll.nom


def detruire(tid):
    tresor = sg.db.session.get(Tresor, int(tid)) or Tresor(id=int(tid))
    tresor.destroyed = True
    sg.db.upsert(tresor)


@event.listens_for(Event, 'before_insert', propagate=True)
def mark_tresors_detruits(mapper, connection, target):
    # Potion ou parchemin utilisé, lancé ou reçu (pas les objets réutilisables : Lampe Géniale…)
    for m in re.finditer(r"(?:effet\s+(?:de\s+la\s+Potion|du\s+Parchemin)|réussi\s+à\s+lancer\s+la\s+potion|utilisé\s+un\s+trésor(?=.*?été\s+influencé))\s*:\s*\[(\d+)\]", target.mail_body or '', re.S):
        detruire(m.group(1))
    m = re.search(r"votre\s+Lampe\s+Géniale\s+\((\d+)\)(?=.*?se\s+volatilise)", target.mail_body or '', re.S)
    if m:
        detruire(m.group(1))
    # Trésors consommés par l'action (ingrédients, encre…). Relu depuis mail_body : l'enregistrement par merge
    # crée une nouvelle instance, sans les attributs posés par build(). objets n'est rempli que pour l'artisanat.
    if target.objets is None:
        return
    target.lire_objets(target.mail_body)
    if target.type == 'Concassage' and getattr(target, 'tresor_id', None):
        target.tresors_detruits.add(int(target.tresor_id))   # le trésor concassé (nommé dans le sujet, pas dans le texte)
    for tid in target.tresors_detruits:
        detruire(tid)


if __name__ == '__main__':
    e, t = '*' * 49, '=' * 32 + '\r\nMOUNTYHALL - La Terre des Trõlls\r\n' + '=' * 32 + '\r\n\r\nTrõll n°1 : X\r\n\r\n'
    corps = t + e + '\r\nContenu\r\n' + e
    assert mail_lisible('De : Bot <a@b.fr>\nÀ : c@d.fr\n\n[<https://x.fr/y>] ' + corps + "\r\nVous avez configuré votre compte\r\n" + e) == corps
    assert mail_lisible(corps + '\r\n\r\nLe Site        : https://www.mountyhall.com\r\n' + e) == corps
    assert mail_lisible('a\r\n\r\n \r\n\r\n  b\n\nc\nd') == 'a\n\n  b\n\nc\nd'
    assert mail_lisible('sans en-tête ni pied') == 'sans en-tête ni pied' and mail_lisible(None) is None
    assert mouches_perdues('Vous venez de perdre 6 de vos mouches qui') == 'MOUCHES -6' and mouches_perdues('Vous venez de perdre une de vos mouches') == 'MOUCHES -1' and mouches_perdues('rien') is None
    print('OK')
