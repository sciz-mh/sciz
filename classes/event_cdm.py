#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from classes.event import Event
from classes.being import Being, rang_nom
from classes.being_mob import Mob
from classes.being_mob_private import MobPrivate
from classes.being_troll_private import TrollPrivate
from sqlalchemy import event, Column, Integer, String, Boolean, ForeignKey, Index, func, select
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import relationship
import modules.globals as sg
import re, math


# CLASS DEFINITION
class cdmEvent(Event):

    # Constructor is handled by SqlAlchemy do not override

    # Unique identifier
    id = Column(Integer, ForeignKey('event.id', ondelete='CASCADE'), primary_key=True)
    # PA dépensés (« Cette action vous a coûté N PA »)
    pa = Column(Integer)
    # Public Mob ID (target of the cdmEvent)
    mob_id = Column(Integer, ForeignKey('being_mob.id'))
    # Name
    mob_nom = Column(String(50), nullable=False)
    # Tattoo
    mob_tag = Column(String(50))
    # Age
    mob_age = Column(String(50), nullable=False)
    # Type
    mob_race = Column(String(50))
    # cdmEvent level
    cdm_niv = Column(Integer)
    # Injury (%)
    blessure = Column(Integer)
    # Minimum level
    niv_min = Column(Integer)
    # Maxmimum level
    niv_max = Column(Integer)
    # Minimum life points
    pdv_min = Column(Integer)
    # Maximum life points
    pdv_max = Column(Integer)
    # Number of minimum dices for ATT (D6)
    att_min = Column(Integer)
    # Number of maximum dices for ATT (D6)
    att_max = Column(Integer)
    # Number of minimum dices for ESQ (D6)
    esq_min = Column(Integer)
    # Number of maximum dices for ESQ (D6)
    esq_max = Column(Integer)
    # Number of minimum dices for DEG (D3)
    deg_min = Column(Integer)
    # Number of maximum dices for DEG (D3)
    deg_max = Column(Integer)
    # Number of minimum dices for REG (D3)
    reg_min = Column(Integer)
    # Number of maximum dices for REG (D3)
    reg_max = Column(Integer)
    # Number of minimum dices for ARM (D3)
    arm_min = Column(Integer)
    # Number of maximum dices for ARM (D3)
    arm_max = Column(Integer)
    # Minimum physical ARM
    arm_phy_min = Column(Integer)
    # Maximum physical ARM
    arm_phy_max = Column(Integer)
    # Minimum magical ARM
    arm_mag_min = Column(Integer)
    # Maximum magical ARM
    arm_mag_max = Column(Integer)
    # Minimum range for VUE
    vue_min = Column(Integer)
    # Maximum range for VUE
    vue_max = Column(Integer)
    # Special ability description
    capa_desc = Column(String(150))
    # Special ability effect
    capa_effet = Column(String(150))
    # Special ability duration (T)
    capa_tour = Column(Integer)
    # Special ability range
    capa_portee = Column(String(50))
    # Minimum for MM
    mm_min = Column(Integer)
    # Maximum for MM
    mm_max = Column(Integer)
    # Minimum for RM
    rm_min = Column(Integer)
    # Maximum for RM
    rm_max = Column(Integer)
    # Number of attack each turn
    nb_att_tour = Column(Integer)
    # Move speed
    vit_dep = Column(String(10))
    # VLC ?
    vlc = Column(Boolean)
    # Flying ?
    vole = Column(Boolean)
    # Ranged attack ?
    att_dist = Column(Boolean)
    # Magick attack ?
    att_mag = Column(Boolean)
    # DLA progression
    dla = Column(String(50))
    # Self control
    sang_froid = Column(String(50))
    # Minimum turn duration
    tour_min = Column(Integer)
    # Maximum turn duration
    tour_max = Column(Integer)
    # Treasures load
    chargement = Column(String(50))
    # Bonus and malus
    bonus_malus = Column(String(150))

    # Associations
    mob = relationship('Mob', primaryjoin='cdmEvent.mob_id == Mob.id')

    # SQL Table Mapping
    __tablename__ = 'event_cdm'
    # Index créés à la main en production, déclarés ici avec les mêmes noms (recherche du bestiaire)
    __table_args__ = (
        Index('event_cdm_nom_age', 'mob_nom', 'mob_age', 'id'),
        Index('cmd_nom_lower_unaccent_idx', func.lower(func.f_unaccent(mob_nom))),
    )
    __mapper_args__ = {
        'polymorphic_identity': 'Connaissance des Monstres',
        'inherit_condition': id == Event.id
    }

    @hybrid_property
    def vie_min(self):
        if self.blessure is None or self.blessure == 0:
            return self.pdv_min
        return math.floor(self.pdv_min * (100 - min(100, self.blessure + 5)) / 100)

    @hybrid_property
    def vie_max(self):
        if self.blessure is None or self.blessure == 0:
            return self.pdv_max
        return math.ceil(self.pdv_max * (100 - max(1, self.blessure - 4)) / 100)

    # CdM floue : fourchettes larges et nom caché (« Démon Flou ») ; garder le vrai nom s'il est connu
    def build_floue(self):
        self.build()
        self.mob_nom = re.sub(r'^une?\s+', '', self.mob_nom or '')   # « un Démon Flou » → « Démon Flou »
        self.mob_age, self.mob_tag = self.mob_age or '', self.mob_tag or ''   # pas d'âge dans une CdM floue (colonne obligatoire)

    # Additional build logics
    def build(self):
        super().build()
        # Name
        self.mob_nom, self.mob_age, self.mob_tag = Being.parse_name(self.mob_id, self.mob_nom)
        if rang_nom(self.mob_nom) < 2:   # le bestiaire se range par nom : garder celui que l'on connaît déjà
            mob = sg.db.session.get(Mob, self.mob_id)
            if mob is not None and rang_nom(mob.nom) >= rang_nom(self.mob_nom):
                self.mob_nom, self.mob_age, self.mob_tag = mob.nom, mob.age, mob.tag
        if self.mob_race: self.mob_race = self.mob_race.strip()   # tabulation finale dans certains mails
        # cdmEvent Niv 1
        attrs = ['niv', 'pdv', 'att', 'esq', 'deg', 'reg', 'arm', 'arm_phy', 'vue']
        # cdmEvent Niv 2
        if hasattr(self, 'mm_eq'): attrs.append('mm')
        if hasattr(self, 'rm_eq'): attrs.append('rm')
        if self.capa_effet is not None:
            self.capa_effet = re.sub(r'(\n|\|$)', ' ', self.capa_effet)
        self.vlc = sg.parseFrenchBoolean(self.vlc)
        self.att_dist = sg.parseFrenchBoolean(self.att_dist)
        # cdmEvent Niv 3 & 4
        if hasattr(self, 'tour_eq'): attrs.append('tour')
        # cdmEvent Niv 5
        if hasattr(self, 'arm_mag_eq'): attrs.append('arm_mag')
        self.vole = sg.parseFrenchBoolean(self.vole)
        self.att_mag = sg.parseFrenchBoolean(self.att_mag)
        # Actual builds
        for attr in attrs:
            setattr(self, attr + '_min', getattr(self, attr + '_min', None) or getattr(self, attr + '_sup', None) or getattr(self, attr + '_eq', None))   # ligne absente du mail : pas d'erreur
            setattr(self, attr + '_max', getattr(self, attr + '_max', None) or getattr(self, attr + '_inf', None) or getattr(self, attr + '_eq', None))

    def icon(self):
        return 'monster-map-icon.svg'


FOURCHETTES = ('niv', 'pdv', 'att', 'esq', 'deg', 'reg', 'arm', 'arm_phy', 'arm_mag', 'vue', 'mm', 'rm', 'tour')


def recoupe(cdms):
    """[(âge, min, max)] des CdM d'un même monstre, de la plus ancienne à la plus récente -> (min, max) la plus serrée.
    Une CdM qui contredit les autres ne compte que si le monstre a changé d'âge depuis (il a grandi) ; au même âge, elle est ignorée."""
    croise = lambda p, q: tuple(sg.do_unless_none(f, (p[i], q[i])) for i, f in enumerate((max, min)))
    contredit = lambda p: None not in p and p[0] > p[1]
    ages = {}
    for age, lo, hi in cdms:
        avant = ages.pop(age, (None, None))   # l'âge de la dernière CdM en dernier
        r = croise(avant, (lo, hi))
        ages[age] = avant if contredit(r) else r
    out = (None, None)
    for p in reversed(list(ages.values())):   # l'âge actuel d'abord, puis ce que les âges d'avant peuvent encore préciser
        r = croise(out, p)
        out = out if contredit(r) else r
    return out


def cdms_du_monstre(mob_id, trolls):
    """Requête des CdM de ces trõlls sur ce monstre, dans l'ordre : âge et fourchettes"""
    c, e = cdmEvent.__table__, Event.__table__
    return select(c.c.mob_age, *(c.c[a + b] for a in FOURCHETTES for b in ('_min', '_max'))).select_from(c.join(e, e.c.id == c.c.id)).where(
        c.c.mob_id == mob_id, e.c.owner_id.in_(list(trolls))).order_by(e.c.time, e.c.id)


# SQLALCHEMY LISTENERS (same listener types executed in order)
@event.listens_for(cdmEvent, 'before_insert')
def upsert_targetted_mob(mapper, connection, target):
    mob = Mob(id=target.mob_id, nom=target.mob_nom, age=target.mob_age, tag=target.mob_tag, race=target.mob_race)
    sg.db.upsert(mob)


@event.listens_for(cdmEvent, 'after_insert')
def upsert_mob_private(mapper, connection, target):
    # Get or create the MobPrivate
    mob_private = sg.db.session.get(MobPrivate, (target.mob_id, target.owner_id))
    if mob_private is None: mob_private = MobPrivate(mob_id=target.mob_id, viewer_id=target.owner_id)
    # Update it from the cdmEvent (l'état du moment : seulement si la CdM n'est pas plus ancienne que la fiche)
    if not sg.stale(mob_private, target.time):
        sg.copy_properties(target, mob_private,
                           ['blessure', 'capa_desc', 'capa_effet', 'capa_tour', 'capa_portee', 'nb_att_tour', 'vit_dep', 'vlc',
                            'vole', 'att_dist', 'att_mag', 'dla', 'sang_froid', 'chargement', 'bonus_malus'], False)
    cdms = connection.execute(cdms_du_monstre(target.mob_id, [target.owner_id])).mappings().all()   # celle-ci comprise
    for attr in FOURCHETTES:
        # Puis ce que la fiche savait déjà (CdM d'autres membres), sauf si cela contredit
        lo, hi = recoupe([(None, *recoupe([(c['mob_age'], c[attr + '_min'], c[attr + '_max']) for c in cdms])),
                          (None, getattr(mob_private, attr + '_min'), getattr(mob_private, attr + '_max'))])
        setattr(mob_private, attr + '_min', lo)
        setattr(mob_private, attr + '_max', hi)
    sg.touch(mob_private, target.time, target.owner_id)
    # Upsert it
    sg.db.upsert(mob_private)


@event.listens_for(cdmEvent, 'before_insert', propagate=True)
def play(mapper, connection, target):
    TrollPrivate.spend_pa(target.owner_id, int(target.pa) if target.pa is not None else 1, target.time)   # coût du mail, sinon 1 PA


if __name__ == '__main__':   # python3 -m classes.event_cdm
    assert recoupe([('Adulte', 110, 130), ('Adulte', 120, 140)]) == (120, 130) and recoupe([]) == (None, None)
    assert recoupe([('Adulte', 110, 130), ('Vétéran', 130, 150), ('Vétéran', 140, 160)]) == (140, 150)   # Gowap 8107568 : il a grandi
    assert recoupe([('Vénérable', 15, 17), ('Vénérable', 20, None)]) == (15, 17)   # même âge : malus ou bonus du moment
    assert recoupe([('Novice', 110, 130), ('Suprême', 200, None)]) == (200, None) and recoupe([('Novice', 110, 130), ('Suprême', 100, None)]) == (110, 130)
    print('OK')
