#!/usr/bin/env python3
# coding: utf-8
"""Calendrier trõll (Mountypedia, « Calendrier ») : cycles de 378 jours depuis le
Mundidey de la Saison du Hum du 1er cycle, le 26/08/2001. Un cycle = la Saison du Hum
(14 jours) puis 13 mois de 28 jours ; chaque mois commence par un Mundidey."""

import datetime

ORIGINE = datetime.date(2001, 8, 26)
CYCLE = 378
MOIS = ('Saison du Hum', 'Phoenix', 'Mouche', 'Dindon', 'Goblin', 'Démon', 'Limace', 'Rat',
        'Hydre', 'Ver', 'Fungus', 'Vouivre', 'Gnu', 'Scarabée')
DEBUTS = (0,) + tuple(14 + 28 * i for i in range(13))   # jour du cycle où commence chaque mois
JOURS_SEMAINE = ('lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche')
FIXES = {(3, 1): ('sang', 'Le Jour du Sang commence !'), (3, 19): ('silence', "Le Z'nit du Silence commence !"),
         (6, 21): ('obscurite', "Le Z'nit de l'Obscurité commence !"), (9, 22): ('jeun', "Le Z'nit du Jeûn commence !"),
         (10, 25): ('paquerette', "La Journée d'la Paquerette commence !"), (10, 31): ('alouine', "La Fête d'Alouïne commence !"),
         (12, 21): ('folie', "Le Z'nit de Folie commence !"), (12, 25): ('noel', "La Fête de N'hoyël commence !")}


def date_mh(d):
    """(cycle, mois, jour) : mois 0 = Saison du Hum, 1 = Phoenix…, jour à partir de 1."""
    n = (d - ORIGINE).days
    o = n % CYCLE
    m = max(i for i, debut in enumerate(DEBUTS) if debut <= o)
    return n // CYCLE + 1, m, o - DEBUTS[m] + 1


FEMININS = ('Mouche', 'Limace', 'Vouivre')


def nom_mois(m):
    """« du Rat », « de la Limace », « de l'Hydre »."""
    n = MOIS[m]
    return n if m == 0 else ("de l'" if n[0] in 'AEIOUÉH' else 'de la ' if n in FEMININS else 'du ') + n


def de_mois(m):
    """« de la Saison du Hum », « du Rat », « de l'Hydre »."""
    return 'de la ' + MOIS[0] if m == 0 else nom_mois(m)


def mundidey(m, cycle):
    return 'Mundidey %s, %de cycle après Ragnarok' % (de_mois(m), cycle)


def prochain_mundidey(d):
    """(date, mois, cycle, jours restants) du prochain Mundidey, aujourd'hui compris."""
    o = (d - ORIGINE).days % CYCLE
    debut = min([x for x in DEBUTS if x >= o] + [CYCLE])
    jour = d + datetime.timedelta(debut - o)
    cycle, m, _ = date_mh(jour)
    return jour, m, cycle, debut - o


def paques(annee):
    """Dimanche de Pâques (calendrier grégorien, algorithme de Meeus)."""
    a, b, c = annee % 19, annee // 100, annee % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mois = (h + l - 7 * m + 114) // 31
    return datetime.date(annee, mois, (h + l - 7 * m + 114) % 31 + 1)


def jours_speciaux(d):
    """[(icône, message)] du jour, le plus important d'abord : jour fixe, puis Mundidey, puis Sainte Malchance."""
    cycle, m, j = date_mh(d)
    out = []
    if (d.month, d.day) in FIXES:
        out.append(FIXES[(d.month, d.day)])
    if d == paques(d.year):
        out.append(('pahak', 'La Fête de Pähäk commence !'))
    if j == 1 and m == 0:
        out.append(('cycle', 'Un nouveau cycle commence : %s !' % mundidey(0, cycle)))
    elif j == 1:
        out.append(('mundidey', 'Un nouveau Mundidey commence : %s !' % mundidey(m, cycle)))
    if j == 13 and m > 0:   # pas de Sainte Malchance pendant la Saison du Hum
        out.append(('malchance', 'Le Jour de la Sainte Malchance commence (13 %s) !' % nom_mois(m)))
    return out


def message_du_jour(d):
    """(icône, texte) à envoyer à minuit, ou None : un seul message, même si deux jours tombent ensemble."""
    j = jours_speciaux(d)
    return (j[0][0], ' '.join(t for _, t in j)) if j else None


def texte_prochain_mundidey(d):
    jour, m, cycle, n = prochain_mundidey(d)
    date = JOURS_SEMAINE[jour.weekday()] + ' ' + jour.strftime('%d/%m/%Y')
    if n == 0:
        return "C'est aujourd'hui : %s, %s !" % (mundidey(m, cycle), date)
    return 'Prochain Mundidey : %s\n%s, dans %d jour%s' % (mundidey(m, cycle), date.capitalize(), n, 's' if n > 1 else '')


if __name__ == '__main__':
    D = datetime.date
    assert date_mh(D(2001, 8, 26)) == (1, 0, 1)
    assert date_mh(D(2001, 9, 9)) == (1, 1, 1)          # Mundidey du Phoenix, 1er cycle
    assert date_mh(D(2002, 9, 8)) == (2, 0, 1)          # 2e cycle
    assert date_mh(D(2026, 12, 20)) == (25, 6, 22)      # 22 Limace
    assert prochain_mundidey(D(2026, 12, 20)) == (D(2026, 12, 27), 7, 25, 7)
    assert prochain_mundidey(D(2026, 12, 27))[3] == 0
    assert prochain_mundidey(D(2027, 7, 1)) == (D(2027, 7, 11), 0, 26, 10)   # après le Scarabée, un nouveau cycle
    assert paques(2027) == D(2027, 3, 28) and paques(2025) == D(2025, 4, 20)
    assert message_du_jour(D(2026, 12, 27)) == ('mundidey', 'Un nouveau Mundidey commence : Mundidey du Rat, 25e cycle après Ragnarok !')
    assert message_du_jour(D(2027, 7, 11)) == ('cycle', 'Un nouveau cycle commence : Mundidey de la Saison du Hum, 26e cycle après Ragnarok !')
    assert message_du_jour(D(2026, 12, 25)) == ('noel', "La Fête de N'hoyël commence !")
    assert message_du_jour(D(2027, 1, 8))[1] == 'Le Jour de la Sainte Malchance commence (13 du Rat) !'
    assert nom_mois(8) == "de l'Hydre" and nom_mois(11) == 'de la Vouivre' and nom_mois(7) == 'du Rat' and de_mois(0) == 'de la Saison du Hum'
    assert message_du_jour(D(2026, 12, 21)) == ('folie', "Le Z'nit de Folie commence !")
    assert message_du_jour(D(2026, 12, 22)) is None
    # Saison du Hum : pas de Sainte Malchance le 13e jour
    assert all(t[0] != 'malchance' for t in jours_speciaux(D(2026, 7, 10)))
    print('OK')
