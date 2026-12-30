#!/usr/bin/env python3
#coding: utf-8
#
# Commandes « !!sciz ... » de Miaou : son plugin (bots/miaou) envoie ce qui suit « !!sciz » et affiche la réponse à son
# auteur. Mêmes réponses que le bot Discord (modules/commandes.py), dans le Markdown de Miaou.
# « register » et « unregister » sont traités par le plugin et n'arrivent pas ici.

from modules import calendrier, commandes, echos, recap, sante, troll_lookup
from modules.fiches import bestiaire_embed, mob_embed, troll_embed
import datetime, re, requests
import modules.globals as sg

EVENEMENTS = 5
CHOIX = 10   # noms proposés quand plusieurs correspondent

AIDE = """**Commandes SCIZ** : un nom ou un numéro à la place de « qui »
* `!!sciz troll qui` : fiche d'un trõll et ses derniers événements
* `!!sciz mob qui` : fiche d'un monstre et ses derniers événements
* `!!sciz bestiaire nom` : ce qu'on sait d'un type de monstre
* `!!sciz recap qui` : bilan des PV de la cible
* `!!sciz event qui` : derniers événements ; avec un numéro, on peut ajouter un texte à chercher : `!!sciz event 123 CdM`
* `!!sciz dla` : qui peut jouer
* `!!sciz pv` : PV des membres et estimation à la réactivation
* `!!sciz status` : état, fatigue et malus des membres
* `!!sciz echos` : échos de la coterie
* `!!sciz debug` : membres dont les mails, les appels ou les partages posent problème
* `!!sciz mundidey` : date du prochain Mundidey"""


def markdown(md):
    """Markdown de Discord vers celui de Miaou, qui ne connaît ni l'échappement, ni les liens entre < >, ni les listes à tirets"""
    md = re.sub(r'\]\(<([^>]*)>\)', r'](\1)', md)
    md = re.sub(r'\\([^\w\s]|_)', r'\1', md)
    return re.sub(r'(?m)^- ', '* ', re.sub(r'(?m)^-# ', '', md))


def carte(embed):
    """Une carte Discord en texte pour Miaou"""
    titre = markdown(embed.title or '')
    if embed.url:   # le lien sur le numéro : un nom a souvent des crochets, que Miaou refuse dans un lien
        titre, n = re.subn(r'\((\d+)\)\s*$', lambda m: '([%s](%s))' % (m.group(1), embed.url), titre)
        titre += '' if n else ' ([voir](%s))' % embed.url
    out, courts = (['## ' + titre] if titre else []) + ([embed.description] if embed.description else []), []
    def vide():
        if courts:
            out.append(' | '.join(courts))
            courts.clear()
    for f in embed.fields:
        if f.inline:
            courts.append('**%s** %s' % (f.name, f.value.replace('\n', ', ')))
            if len(courts) == 4:
                vide()
        else:
            vide()
            out.append('**%s**\n%s' % (f.name, f.value))
    vide()
    if embed.footer.text:
        out.append(embed.footer.text)
    return '\n'.join([out[0]] + [markdown(x) for x in out[1:]]) if titre else '\n'.join(markdown(x) for x in out)


def _choisit(commande, texte, lignes):
    """(numéro, None) si un seul être correspond, sinon (None, réponse). lignes(texte) : [(numéro, nom, précision)]"""
    m = re.fullmatch(r'(?:.*\()?(\d{1,9})\)?', texte)   # « 123 », ou « Nom (123) » proposé pendant la frappe
    if m:
        return int(m.group(1)), None
    if not texte:
        return None, 'Il manque un nom ou un numéro : `!!sciz %s 123`' % commande
    rows = lignes(texte)
    exacts = [r for r in rows if (r[1] or '').lower() == texte.lower()]
    rows = exacts if len(exacts) == 1 else rows
    if len(rows) == 1:
        return int(rows[0][0]), None
    if not rows:
        return None, 'Aucun résultat pour « %s ».' % texte
    return None, 'Plusieurs correspondent :\n' + '\n'.join('* `!!sciz %s %s` : %s%s' % (commande, r[0], r[1], ' [%s]' % r[2] if r[2] else '') for r in rows[:CHOIX]) \
        + ('\n%d autres : précisez le nom.' % (len(rows) - CHOIX) if len(rows) > CHOIX else '')


def _fiche(hooks, embed, being_id):
    return carte(embed) + '\n' + carte(commandes.last_events_embed(commandes.last_events(hooks, being_id, EVENEMENTS)))


def _troll(hooks, reste):
    trolls = lambda t: [(r[0], r[1], None) for r in troll_lookup.search_trolls(t, commandes.CHOIX_MAX)]
    i, erreur = _choisit('troll', reste, trolls)
    if erreur:
        return erreur
    res = commandes.troll_fiche(hooks, i)
    return _fiche(hooks, troll_embed(*res), i) if res else 'Aucune donnée de coterie pour ce trõll (%d).' % i


def _mob(hooks, reste):
    i, erreur = _choisit('mob', reste, lambda t: commandes.mob_choices(hooks, t))
    if erreur:
        return erreur
    f = commandes.mob_fiche(hooks, i)
    return _fiche(hooks, mob_embed(f), i) if f else 'Aucune donnée de coterie pour ce monstre (%d).' % i


def _bestiaire(hooks, reste):
    mob = commandes.parse_mob(reste)
    if mob is None:
        noms = commandes.search_mobs(reste)
        if len(noms) != 1:
            return ('Plusieurs correspondent :\n' + '\n'.join('* `!!sciz bestiaire %s`' % n for n in noms[:CHOIX])
                    + ('\n%d autres : précisez le nom.' % (len(noms) - CHOIX) if len(noms) > CHOIX else '')) if noms else 'Aucun monstre pour « %s ».' % reste
        mob = commandes.parse_mob(noms[0])
    texte = sg.req.bestiaire(*mob)
    return 'Aucune CdM connue pour %s [%s].' % mob if 'Basé sur 0 CDM' in texte else carte(bestiaire_embed(texte))


def _event(hooks, reste):
    m = re.match(r'(\d{1,9}|.*?\(\d{1,9}\))\s+(.+)', reste)
    qui, filtre = m.groups() if m else (reste, None)
    i, erreur = _choisit('event', qui, lambda t: commandes.event_choices(hooks, t))
    if erreur:
        return erreur
    nom, lignes = commandes.events(hooks, i, EVENEMENTS, filtre)
    return carte(commandes.last_events_embed(lignes, 'Derniers événements de %s (%d)' % (nom, i) + (' : « %s »' % filtre if filtre else ''),
                                             'Aucun événement contenant « %s » parmi les derniers de la coterie.' % filtre if filtre else None))


def _recap(hooks, reste):
    i, erreur = _choisit('recap', reste, lambda t: commandes.event_choices(hooks, t))
    if erreur:
        return erreur
    r = commandes.bilan(hooks, i)
    return carte(commandes.recap_embed(r)) if r else 'Rien de connu par la coterie sur %d ces %d derniers jours.' % (i, recap.JOURS)


def _etat(build, lit=commandes.coterie_status):
    return lambda hooks, reste: '\n'.join(carte(e) for nom, rows, hidden in lit(hooks) for e in commandes.etat_embeds(nom, rows, hidden, build))


def _echos(hooks, reste, trolls=(), prives=None):
    """prives (liste) : reçoit le numéro des échos privés rendus"""
    out = []
    for nom, _, liste in commandes.lit_echos(hooks, trolls=trolls):
        for e in liste:
            if e['prive'] and prives is not None:
                prives.append(e['id'])
            out.append('## %s ([voir](https://www.sciz.fr/echos?echo=%d))\n%s%s\nPour : %s%s%s' % (e['titre'], e['id'], markdown(e['texte']),
                       '\n(image sur sciz.fr)' if e['images'] else '', e['pour'][:300], ' | privé' if e['prive'] else '', e['expiration'].strftime(" | jusqu'au %d/%m à %Hh%M") if e['expiration'] else ''))
    return '\n'.join(out) or 'Aucun écho pour vous pour le moment.'


def echos_du_troll(hook, troll, cle):
    """Réponse à « !!sciz echos » du joueur authentifié chez Miaou avec ce trõll ; None si elle lui a été envoyée.
    Tout membre peut lire le jeton de la coterie, donc se faire passer ici pour un autre : les échos privés ne partent
    qu'à l'adresse de Miaou, qui les montre au joueur dont la demande porte cette clé."""
    coterie, prives = hook.coterie, []
    if not troll:
        return _echos([hook], '') + "\n*Pour lire aussi vos échos privés, authentifiez votre trõll dans les préférences de Miaou.*"
    if troll not in {p.user_id for p in coterie.partages_actifs or []}:
        return _echos([hook], '')
    texte = _echos([hook], '', [troll], prives)
    r = requests.post(sg.conf[sg.CONF_HOOK_SECTION]['Miaou'][sg.CONF_HOOK_URL], headers={'Authorization': hook.jwt},
                      data={'reponse': cle, 'message': texte, 'partage': '' if prives else '1'}, timeout=10)
    if r.status_code != 200 or r.text != 'ok':
        sg.logger.warning('Échos refusés par Miaou (%s)' % r.status_code)
        return _echos([hook], '') + '\n*Vos échos privés n\'ont pas pu être affichés : lisez-les sur sciz.fr.*'
    echos.marque_lus(coterie, [troll], [e.id for e, _ in echos.visibles(coterie, [troll])])
    return None


def noms(hook, commande, texte):
    """Noms proposés pendant la frappe de « !!sciz <commande> texte »"""
    if commande == 'bestiaire':
        return commandes.search_mobs(texte)[:CHOIX]
    if commande == 'troll':
        if texte:
            rows = troll_lookup.search_trolls(texte, CHOIX)
        else:   # rien de tapé : les membres
            rows = sorted(((p.user_id, p.user.troll.nom) for p in hook.coterie.partages_actifs or []), key=lambda r: (r[1] or '').lower())
        rows = [(r[0], r[1], None) for r in rows]
    elif commande in ('mob', 'event', 'recap'):
        rows = (commandes.mob_choices if commande == 'mob' else commandes.event_choices)([hook], texte)
    else:
        return []
    return ['%s%s (%d)' % (r[1], ' [%s]' % r[2] if r[2] else '', r[0]) for r in rows[:CHOIX]]


COMMANDES = {
    'troll': _troll, 'mob': _mob, 'bestiaire': _bestiaire, 'event': _event, 'recap': _recap, 'echos': _echos,
    'dla': _etat(commandes.dla_lines), 'pv': _etat(commandes.pv_lines), 'status': _etat(commandes.status_lines),
    'debug': _etat(lambda rows, now: (sante.lignes(rows, now), []) if rows else ([], []), commandes.coterie_sante),
    'mundidey': lambda hooks, reste: calendrier.texte_prochain_mundidey(datetime.date.today()),
    'ping': lambda hooks, reste: re.sub(r'(?m)^', ' ' * 4, commandes.PING),
    'aide': lambda hooks, reste: AIDE,
}


def repond(hook, demande):
    """Réponse (Markdown de Miaou) à ce qui suit « !!sciz »"""
    mot, _, reste = re.sub(r'\s+', ' ', demande).strip().partition(' ')
    f = COMMANDES.get(sg.flatten(mot))
    return f([hook], reste.strip()) if f else 'Commande inconnue. `!!sciz aide` donne la liste.'


# AUTO-CONTRÔLE : python3 -m modules.miaou
if __name__ == '__main__':
    import discord
    assert markdown('- a\\_b ([12](<https://x.fr/?a=1>))\n-# pied') == '* a_b ([12](https://x.fr/?a=1))\npied'
    e = discord.Embed(title='Zombi [Ancien] (12)', url='https://x.fr/12', description='Mort-Vivant')
    e.add_field(name='PV', value='10-20'); e.add_field(name='Vu', value='1 / 2\nle 3'); e.add_field(name='Sorts', value='- A\n- B', inline=False); e.set_footer(text='AA')
    assert carte(e) == '## Zombi [Ancien] ([12](https://x.fr/12))\nMort-Vivant\n**PV** 10-20 | **Vu** 1 / 2, le 3\n**Sorts**\n* A\n* B\nAA', carte(e)
    rows = [(1, 'Bob', None), (2, 'Bobby', 'Ancien')]
    assert _choisit('mob', '42', None) == _choisit('mob', 'Zombi (vieux) [Ancien] (42)', None) == (42, None) and _choisit('mob', 'bob', lambda t: rows) == (1, None)
    assert _choisit('mob', 'bo', lambda t: rows)[1].endswith('* `!!sciz mob 1` : Bob\n* `!!sciz mob 2` : Bobby [Ancien]') and _choisit('mob', 'x', lambda t: [])[0] is None
    assert repond(None, '  AIDE ') == AIDE and 'inconnue' in repond(None, '%troll:1') and 'inconnue' in repond(None, '')
    assert set(re.findall(r'!!sciz (\w+)', AIDE)) == set(COMMANDES) - {'ping', 'aide'}
    print('OK')
