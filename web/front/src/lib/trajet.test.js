// node src/lib/trajet.test.js
import assert from 'node:assert'
import { marche, pas, prixTgv, terrain, trajets } from './trajet.js'

const P = (x, y, n) => ({ x, y, n })
assert.equal(pas(P(0, 0, -10), P(5, 3, -10), true), 5) // diagonales au même prix
assert.equal(pas(P(0, 0, -10), P(5, 3, -13), true), 8) // 3 cases en changeant de niveau, puis 2
assert.equal(pas(P(0, 0, -10), P(0, 0, -13), true), 6)
assert.equal(pas(P(0, 0, -10), P(5, 3, -10), false), 10)
assert.equal(pas(P(0, 0, 0), P(10, 0, 0), true), 5)
assert.equal(pas(P(0, 0, 0), P(10, 0, 0), false), 10)
assert.equal(pas(P(0, 0, -2), P(100, 0, -2), true), 8 + 48) // par la surface

// Prix relevés en jeu depuis la station « Labo »
const st = (x, y, n, prix, facteur) => ({ x, y, n, prix, facteur })
const labo = st(-55, 27, -90, 0, 0.6)
const RELEVES = [[-85, 10, -75, 108], [-50, 30, -70, 144], [-85, -30, -75, 198], [10, 60, -65, 220], [-20, 30, -50, 261]]
for (const [x, y, n, gg] of RELEVES) assert.equal(prixTgv(labo, st(x, y, n, 0, 0.6)), gg)

const vide = terrain([], [], [])
assert.ok(marche(P(0, 0, -10), P(30, 12, -10), vide, true).cases.every((c) => Math.abs(c.y - c.x * 0.4) <= 1.5)) // pas de coude inutile
assert.equal(marche(P(0, 0, -10), P(30, -20, -25), vide, true).pa, pas(P(0, 0, -10), P(30, -20, -25), true))
assert.equal(marche(P(0, 0, -10), P(1, 0, -10), terrain([P(0, 0, -10)], [], []), true).pa, 2) // départ occupé
const mur = terrain([], [P(1, 0, -10)], [[2, 1, -50]])
const m = marche(P(0, 0, -10), P(4, 0, -10), mur, true)
assert.equal(m.pa, 4); assert.ok(m.cases.every((c) => !mur.danger(c.x, c.y, c.n)))
assert.ok(mur.danger(2, 1, -50) && !mur.danger(2, 1, -51) && !mur.danger(2, 1, 0))
assert.ok(marche(P(0, 0, -10), P(1, 0, -10), mur, true)) // on peut viser une case dangereuse

const gares = [st(2, 0, -10, 0, 0.6), st(98, 0, -10, 0, 0.6), st(60, 0, -10, 0, 0.6), st(99, 0, -10, 20000, 0.1)]
let t = trajets(P(0, 0, -10), P(100, 0, -10), { stations: gares, terrain: vide })
assert.deepEqual([t[0].pa, t[0].etapes.map((e) => e.type)], [10, ['marche', 'tgv', 'marche']])
assert.equal(t.at(-1).gg, 0); assert.ok(t.at(-1).pa > 50 && t.every((c, i) => !i || (c.pa > t[i - 1].pa && c.gg < t[i - 1].gg)))
assert.equal(trajets(P(0, 0, -10), P(100, 0, -10), { stations: gares, terrain: vide, budget: 10 }).length, 1)
const portail = { entree: P(0, 3, -10), sortie: P(100, 3, -10) }
t = trajets(P(0, 0, -10), P(100, 0, -10), { portails: [portail], terrain: vide })
assert.deepEqual([t.length, t[0].pa, t[0].etapes.map((e) => e.type)], [1, 10, ['marche', 'portail', 'marche']])
// T.G.V. puis portail : le retour se lit bien à l'endroit
t = trajets(P(0, 0, -10), P(100, 90, -10), { stations: gares, portails: [{ ...portail, entree: P(97, 0, -10), sortie: P(100, 89, -10) }], terrain: vide })
assert.deepEqual([t[0].pa, t[0].etapes.map((e) => e.type)], [2 + 6 + 1 + 4 + 1, ['marche', 'tgv', 'marche', 'portail', 'marche']])
console.log('trajets OK')
