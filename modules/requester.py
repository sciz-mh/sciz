#!/usr/bin/env python3
#coding: utf-8

# IMPORTS
from classes.being_mob import Mob
from classes.being_mob_private import MobPrivate
from classes.event_cdm import cdmEvent
from sqlalchemy import tuple_
import modules.globals as sg


PAS = {'pdv': 10, 'mm': 100, 'rm': 100}   # les CdM donnent ces caracs par tranches


def moyennes(fourchettes, pas=1):
    """[(min, max)] de plusieurs monstres -> (moyenne des min, moyenne des max) : la fourchette du monstre typique, sans qu'un
    monstre hors norme l'élargisse. Les fourchettes incomplètes (« supérieurs à 200 ») ne comptent que si aucune n'est complète ;
    celles qui se contredisent (min > max) qu'en dernier recours."""
    completes = [(a, b) for a, b in fourchettes if a is not None and b is not None and a <= b]
    gardees = completes or [(a, b) for a, b in fourchettes if (a is None) != (b is None)] or [(b, a) for a, b in fourchettes]
    moyenne = lambda v: round(sum(v) / len(v) / pas) * pas if v else None
    return moyenne([a for a, _ in gardees if a is not None]), moyenne([b for _, b in gardees if b is not None])


# CLASS DEFINITION
class Requester:

    def bestiaire_check(self, mobs):
        """« nom âge » des monstres qui ont au moins une CdM"""
        couples = list({(str(m['name']), str(m['age'])) for m in mobs})
        res = sg.db.session.query(cdmEvent.mob_nom, cdmEvent.mob_age).filter(tuple_(cdmEvent.mob_nom, cdmEvent.mob_age).in_(couples)).distinct().all() if couples else []
        return [nom + ' ' + age for nom, age in res]

    def bestiaire(self, name, age):
        pm, n, unique = self.bestiaire_mob(name, age)
        return sg.no.stringify(pm, None, None) + '\nBasé sur %s CDM de %s monstre%s' % (n, unique, 's' if unique > 1 else '',)

    def bestiaire_mob(self, name, age):
        """(MobPrivate consolidé, nombre de CdM, nombre de monstres) pour ce nom et cet âge"""
        # Get all the related CdM
        # La table des CdM seule : lire aussi les événements (13 Go, avec leur mail) prenait jusqu'à une minute
        cdm = cdmEvent.__table__
        res = sg.db.session.query(cdm).filter(cdm.c.mob_nom == name, cdm.c.mob_age == age).order_by(cdm.c.id.desc()).all()
        unique = set()
        # Create a mob private
        pm = MobPrivate()
        pm.mob = Mob(nom=name, age=age)
        pm.mob = Mob.link_metamob(pm.mob, rebind=True)
        # Copy the fixed properties and compute a set of cdms regrouped by mob id
        list_of_cdm_by_mob_id = {}
        for p in res:
            unique.add(p.mob_id)
            sg.copy_properties(p, pm, ['capa_desc', 'capa_effet', 'capa_tour', 'capa_portee', 'nb_att_tour',
                                       'vit_dep', 'vlc', 'vole', 'att_dist', 'att_mag'], False)
            if p.mob_id in list_of_cdm_by_mob_id:
                list_of_cdm_by_mob_id[p.mob_id] = list_of_cdm_by_mob_id[p.mob_id] + [p]
            else:
                list_of_cdm_by_mob_id[p.mob_id] = [p]
        # Compute floating properties
        for attr in ['niv', 'pdv', 'att', 'esq', 'deg', 'reg', 'arm_phy', 'arm_mag', 'vue', 'mm', 'rm', 'tour']:
            attr_min = attr + '_min'
            attr_max = attr + '_max'
            # Fourchette de chaque monstre (ses CdM se recoupent), puis la moyenne de tous les monstres
            fourchettes = []
            for cdms in list_of_cdm_by_mob_id.values():
                mins = [v for v in (getattr(cdm, attr_min) for cdm in cdms) if v is not None]
                maxs = [v for v in (getattr(cdm, attr_max) for cdm in cdms) if v is not None]
                fourchettes.append((max(mins, default=None), min(maxs, default=None)))
            _min, _max = moyennes(fourchettes, PAS.get(attr, 1))
            if _min is not None: setattr(pm, attr_min, _min)
            if _max is not None: setattr(pm, attr_max, _max)
        return pm, len(res), len(unique)


if __name__ == '__main__':   # python3 -m modules.requester
    assert moyennes([(190, 210), (350, 370), (330, 350), (200, None)]) == (290, 310)   # la vague ne compte pas
    assert moyennes([(230, 250), (240, 260), (250, 270), (237, 249)], 10) == (240, 260) and moyennes([(1700, 1900), (1800, 2100)], 100) == (1800, 2000)
    assert moyennes([(200, None), (400, None)]) == (300, None) and moyennes([(None, 50)]) == (None, 50)
    assert moyennes([(300, 250), (200, 220)]) == (200, 220) and moyennes([(20, 18), (None, None)]) == (18, 20) and moyennes([(None, None)]) == (None, None) == moyennes([])
    print('OK')
