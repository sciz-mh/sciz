// node src/lib/extension.test.js
import assert from 'node:assert/strict'
import '../../public/sciz.dev.js'

const { heure, nomAge, distance, associe, concernee, couleurPv, etatTroll, compare, largeurs, estSuivant, estDeguise } = globalThis.SCIZ_TEST
assert.equal(heure('28/12/2026 10:28:52').ms - heure('28/12/2026 10:28:39').ms, 13000)
assert.equal(heure('hier'), null)
assert.deepEqual(nomAge('Gowap Apprivoisé [Ancêtre] Prïncé Albért'), ['Gowap Apprivoisé', 'Ancêtre'])
assert.equal(nomAge('Sortie de Portail'), null)
assert.equal(distance({ x: -40, y: -59, n: -78 }, { x: -45, y: -56, n: -83 }), 5)

const l = (h, ...ids) => ({ ms: heure('28/12/2026 ' + h).ms, ids })
const e = (h, id, def_id) => ({ time: '28/12/2026 ' + h, id, def_id })
const ids = (r) => r.map((x) => x.map((y) => y.id))
// Au plus près dans le temps, et rien au-delà de 5 s
assert.deepEqual(ids(associe([l('10:00:00'), l('10:00:04')], [e('10:00:04', 'b'), e('10:00:01', 'a'), e('10:00:20', 'c')])), [['a'], ['b']])
// À la même seconde, l'être cité départage
assert.deepEqual(ids(associe([l('10:00:00', 7), l('10:00:00', 8)], [e('10:00:00', 'huit', 8), e('10:00:00', 'sept', 7)])), [['sept'], ['huit']])
// Effet de zone : chaque cible citée reçoit la notification groupée, pas une ligne sans rapport
const explo = { ...e('10:00:01', 'explo', 1), message: 'Explo de A (1) : PV -3D3\nAffectés (2) :\n- Mohrg [Ancien] (7) : PV -5\n- Zombi (18) : PV -6' }
const zone = (...i) => ({ ...l('10:00:00'), ids: i })
assert.deepEqual(associe([zone(1, 7), zone(1, 18), zone(1, 8)], [explo]).map((x) => x.length), [1, 1, 0])
assert.equal(concernee(explo.message, [1, 18]), '- Zombi (18) : PV -6')
assert.equal(concernee(explo.message, [1]), undefined)
// Deux événements SCIZ pour une seule ligne du jeu
assert.deepEqual(ids(associe([l('10:00:00')], [e('10:00:00', 'a'), e('10:00:01', 'b'), e('10:00:04', 'c')])), [['a', 'b']])

const midi = heure('28/12/2026 12:00:00').ms
assert.deepEqual(etatTroll({ pdv: 246, pdv_max: 260, dla: '28/12 14:11:00', pa: 2 }, midi), ['246/260', '14h11 | 2 PA'])
assert.deepEqual(etatTroll({ pdv: 60, pdv_max: 260, dla: '28/12 11:59:00', pa: 0 }, midi), ['60/260', '11h59 | 0+6 PA'])
// Très ancienne ou l'an prochain : le jour est écrit, et la DLA du 1er janvier n'est pas « passée »
assert.deepEqual(etatTroll({ pdv: null, dla: '19/11 13:05:00', pa: 0 }, midi), ['', '19/11 13h05 | 0 PA'])
assert.deepEqual(etatTroll({ dla: '01/01 02:00:00', pa: 6 }, heure('31/12/2026 20:00:00').ms), ['', '02h00 | 6 PA'])
assert.deepEqual(etatTroll({ dla: '28/12 14:11:00', dla_suivante: '28/12 23:02:00', pa: 2 }, midi), ['', '14h11→23h02 | 2 PA'])
assert.deepEqual(etatTroll({}, midi), ['', ''])
assert.equal(new Set([75, 50, 25, 24].map((pdv) => couleurPv({ pdv, pdv_max: 100 }))).size, 4)
const champ = (name, value) => ({ name, value })
assert.deepEqual(compare([champ('Recap', 'x'), champ('PV', '190-210'), champ('Divers', 'Vitesse : Rapide\t\nVole : non')], [champ('PdV', '100-210'), champ('Armure Physique', '3-19')]),
  [['PV', '190-210', '100-210'], ['ARMP', '', '3-19'], ['Vitesse', 'Rapide', ''], ['Vole', 'Non', '']])
assert.deepEqual(compare([champ('Recap', 'x'), champ('Position', '1 / 2 / 3')], []), [])
assert.deepEqual(largeurs(984, 400, 260, 70), { race: 70, guilde: 260 })   // assez de place : tout tient
assert.deepEqual(largeurs(600, 400, 260, 70), { race: 70, guilde: 130 })   // la guilde se serre
assert.deepEqual(largeurs(400, 400, 260, 70), { race: 70, guilde: 90 })    // pas en dessous de 90
assert.ok(['Gros Gowap Apprivoisé', 'Familier', 'Gnu Domestique Vorace', "Mouch'oo Majestueux Domestique", 'Nâ-Hàniym-Hééé', 'Golem de cuir', 'Golem de Métal', 'Golem de Mithril', 'Golem de Papier'].every(estSuivant))
assert.ok(!['Gowap Sauvage', 'Gnu Sauvage Coriace', "Mouch'oo Sauvage", 'Golem de Fer', 'Golem de Pierre', "Golem d'Argile", 'Golem de Neige', 'Mohrg', null].some(estSuivant))
assert.deepEqual(['Créature Floue', 'Poisson Rouge [Légendaire]', 'Gros Abishaii Rose [Novice]', 'Gnoll Flou [Ancien]', 'Abishaii Vert', null].map(estDeguise), [true, true, true, false, false, false])
console.log('extension : ok')
