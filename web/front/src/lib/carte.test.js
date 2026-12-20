// node src/lib/carte.test.js
import assert from 'node:assert/strict'
import { amas, diplomate, estUnique, filtre, lieuCommun, parCase } from './carte.js'

// 3 000 éléments, les deux tiers serrés autour de deux points
let g = 7
const alea = (n) => { g = (g * 16807) % 2147483647; return g % n }
const els = Array.from({ length: 3000 }, (_, i) => ({ cat: i % 5 ? 'monstres' : 'trolls', vu: 0, ...(i % 3 ? { x: (i % 2 ? 40 : -30) + alea(21), y: alea(21) } : { x: alea(201) - 100, y: alea(201) - 100 }) }))
els.push({ cat: 'danger', x: 99, y: 99 }, { cat: 'tresors', vu: 0, x: 300, y: 300 })
for (const t of [1.5, 3, 6, 12, 19]) {
  const tas = amas(parCase(els), t)
  assert.equal(tas.reduce((n, a) => n + a.els.length, 0), 3001, 'rien de perdu, dangers à part')
  for (const a of tas) for (const b of tas) assert.ok(a === b || Math.hypot(a.x - b.x, a.y - b.y) * t >= a.r + b.r - 1e-6, 'pas de chevauchement')
  for (const a of tas) for (const b of tas) if (a.els.length > b.els.length) assert.ok(a.r >= b.r, 'plus gros = plus nombreux')
  const seul = tas.find((a) => a.els[0].cat === 'tresors')
  assert.deepEqual([seul.x, seul.y, seul.els.length], [300, 300, 1], 'un élément isolé reste à sa place')
}
assert.deepEqual(['Grosse Liche', 'Balrog de Second Cercle', 'Sidoine', 'Hydre Gargantuesque', 'Petit Beholder', 'Zombi de Khrol le roi Hydre Nouveau', 'Gobelin', 'Liches'].map(estUnique), [true, true, true, true, true, false, false, false])
assert.deepEqual(['Portail de Téléportation', 'Sortie de Portail', 'Portail Démoniaque', 'Téléporteur'].map((nom) => lieuCommun({ nom })), [false, false, true, true])
const cherche = (criteres, figees) => ['gobelin novice', 'gobelin doyen', 'liche novice'].filter((c) => filtre({ cats: new Set(['lieux']), figees, n: [-110, 0], criteres, nivMin: null, nivMax: null, familles: [] })({ cat: 'lieux', n: -5, cherche: c })).length
assert.deepEqual(['"gobelin novice"', '"novice gobelin"', '"gob"', '"liche"', '"', '"gobelin" doyen'].map((t) => cherche([t])), [1, 0, 0, 1, 3, 1])
// Chaque critère : tous ses mots (ET) ; entre critères : OU
assert.deepEqual([cherche(['Gobelin novice']), cherche(['gobelin', 'novice']), cherche(['liche doyen']), cherche(['liche', 'doyen']), cherche([]), cherche(['', ' '])], [1, 3, 0, 2, 3, 3])
assert.equal(cherche(['balrog'], new Set(['lieux'])), 3, 'une catégorie figée ignore la recherche')
{
  const d = diplomate([{ genre: 'sortes', cible: 'Mohrg', statut: 'ennemi' }, { genre: 'espece', cible: 'Gros Mohrg', statut: 'ami' }])
  const m = (nom) => d({ genre: 'monstres', id: 1, nom, age: 'Antique' })?.statut
  assert.deepEqual(['Mohrg', 'Mohrg Archaïque', 'Gros Mohrg', 'Mohrgette', 'Gobelin'].map(m), ['ennemi', 'ennemi', 'ami', undefined, undefined], 'toutes sortes, sauf une règle plus précise')
}
console.log('carte OK')
