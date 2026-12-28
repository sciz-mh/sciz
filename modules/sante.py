#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""/sciz debug : membres de la coterie dont les mails, les appels MountyHall, les partages ou la diffusion ne marchent pas."""

import datetime

MAILS_JOURS = 2    # sans événement depuis plus longtemps : signalé
APPELS_JOURS = 3   # sans appel réussi depuis plus longtemps : signalé (une limite d'un appel par jour peut dépasser 48 h)
PARTAGES = (('sharingEvents', 'événements'), ('sharingProfile', 'profil'), ('sharingView', 'vue'))
GROUPES = (('mails', '🔴 **Pas de mails**'), ('refus', '🟠 **Mot de passe refusé**'), ('desactive', '🟠 **Désactivé à MountyHall**'),
           ('echec', '🟠 **Appels en échec**'), ('zero', '🟠 **Appels à 0**'), ('cle', '🟡 **Pas de mot de passe**'),
           ('partage', '🟡 **Partage coupé**'), ('diffusion', '🟡 **Diffusion coupée**'))


def jour(t, now):
    return 'jamais' if t is None else t.strftime('%d/%m' if t.year == now.year else '%Y')


def appels(m, now):
    """(groupe, date) du souci d'appels d'un membre, ou None si tout marche"""
    if not m['cle']:
        return 'cle', None
    if m['desactive'] or m['status'] == 6:
        return 'desactive', None
    if not m['max']:
        return ('refus', jour(m['appel'], now)) if m['status'] in (2, 3) else ('zero', jour(m['fiche'], now))
    if m['fiche'] is None or now - m['fiche'] > datetime.timedelta(days=APPELS_JOURS):
        return 'echec', jour(m['fiche'], now)
    return None


def lignes(membres, now):
    """Lignes de la carte : une par souci, avec tous les membres concernés (un membre peut être dans plusieurs)"""
    groupes, touches = {}, set()
    for m in sorted(membres, key=lambda m: m['nom'].lower()):
        soucis = [appels(m, now)]
        if m['mail'] is None or now - m['mail'] > datetime.timedelta(days=MAILS_JOURS):
            soucis.append(('mails', jour(m['mail'], now)))
        if m['coupes']:
            soucis.append(('partage', ', '.join(m['coupes'])))
        if not m['diffusion']:
            soucis.append(('diffusion', None))
        for cle, detail in filter(None, soucis):
            groupes.setdefault(cle, []).append(m['nom'] + (' (%s)' % detail if detail else ''))
            touches.add(m['id'])
    if not touches:
        return ['Aucun souci sur %d membre%s.' % (len(membres), 's' if len(membres) > 1 else '')]
    return ['%d membre%s sur %d à vérifier' % (len(touches), 's' if len(touches) > 1 else '', len(membres)), ''] \
        + ['%s (%d) : %s' % (titre, len(groupes[cle]), ', '.join(groupes[cle])) for cle, titre in GROUPES if cle in groupes]


def membres(coterie):
    """État de chaque membre actif de la coterie (jamais le mot de passe lui-même, seulement s'il existe)"""
    from sqlalchemy import text
    import modules.globals as sg
    partages = {p.user_id: p for p in coterie.partages_actifs or []}
    if not partages:
        return []
    rows = sg.db.session.execute(text("""
        select u.id, coalesce(b.nom, u.id::text) as nom, coalesce(u.mh_api_key, '') <> '' as cle,
               coalesce(u.max_mh_sp_dynamic, 0) as max, u.mh_sp_avant_desactivation is not null as desactive,
               t.last_sp4_update_at as fiche, c.status, c.time as appel, e.time as mail
        from sciz.user u
        left join sciz.being b on b.id = u.id
        left join sciz.being_troll_private t on t.troll_id = u.id and t.viewer_id = u.id
        left join lateral (select status, time from sciz.user_mh_call where user_id = u.id and type = 'Dynamique'
                           order by time desc limit 1) c on true
        -- borne sur time : d'anciens événements n'ont pas de date, et sortiraient en premier
        left join lateral (select time from sciz.event where owner_id = u.id and time <= now()::timestamp + interval '1 day' order by time desc limit 1) e on true
        where u.id = any(:ids)"""), {'ids': list(partages)}).mappings()
    return [dict(r, coupes=[nom for attr, nom in PARTAGES if not getattr(partages[r['id']], attr)],
                 diffusion=partages[r['id']].hookPropagation) for r in rows]


if __name__ == '__main__':
    now = datetime.datetime(2026, 12, 28, 12)
    il_y_a = lambda **k: now - datetime.timedelta(**k)
    def M(nom, **k):
        return dict(dict(id=nom, nom=nom, cle=True, max=6, desactive=False, fiche=il_y_a(hours=3), status=0, appel=il_y_a(hours=3),
                         mail=il_y_a(hours=1), coupes=[], diffusion=True), **k)
    r = '\n'.join(lignes([
        M('Ok'), M('Lent', max=1, fiche=il_y_a(hours=50)), M('Muet', mail=il_y_a(days=400), max=0, diffusion=False), M('Vide', mail=None, cle=False),
        M('Refus', max=0, status=3), M('Zero', max=0, fiche=None), M('Echec', status=4, fiche=il_y_a(days=5)),
        M('Parti', desactive=True), M('Sans', cle=False, max=0), M('Discret', coupes=['profil', 'vue'])], now))
    assert r == """8 membres sur 10 à vérifier

🔴 **Pas de mails** (2) : Muet (2025), Vide (jamais)
🟠 **Mot de passe refusé** (1) : Refus (28/12)
🟠 **Désactivé à MountyHall** (1) : Parti
🟠 **Appels en échec** (1) : Echec (23/12)
🟠 **Appels à 0** (2) : Muet (28/12), Zero (jamais)
🟡 **Pas de mot de passe** (2) : Sans, Vide
🟡 **Partage coupé** (1) : Discret (profil, vue)
🟡 **Diffusion coupée** (1) : Muet""", r
    assert lignes([M('Ok')], now) == ['Aucun souci sur 1 membre.']
    print('sante OK')
