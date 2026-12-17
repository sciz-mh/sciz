// node src/lib/carte.test.js
import assert from 'node:assert/strict'
import { amas, coinZone, dansZone, parCase } from './carte.js'

for (const b of [1, 3, 5, 15]) {
  for (let x = -31; x <= 31; x++) for (let y = -31; y <= 31; y++) assert.ok(dansZone({ ...coinZone(x, y, b), b }, x, y), `${x}/${y} par ${b}`)
}
const cases = parCase([{ cat: 'monstres', x: 1, y: -1, vu: 50 }, { cat: 'monstres', x: 3, y: -3, vu: 5 }, { cat: 'trolls', x: 3, y: -3, vu: 9 }, { cat: 'trolls', x: -1, y: -1, vu: 9 }])
const z = [...amas(cases, 5).values()]
assert.deepEqual(z.map((a) => [a.mx, a.my, a.n, a.gr]), [[2, -2, 2, [['trolls', 1, 9], ['monstres', 2, 5]]], [-1, -1, 1, [['trolls', 1, 9]]]])
assert.equal(amas(cases, 1).size, 3)
console.log('carte OK')
