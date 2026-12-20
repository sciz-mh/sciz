// node src/lib/calendrier.test.js
import assert from 'node:assert/strict'
import { dateMh, iconeDuJour, paques, prochainMundidey, texteDateMh } from './calendrier.js'

const J = (s, h = 0) => Date.parse(s + 'T00:00:00Z') + h * 3600000
assert.deepEqual(dateMh(J('2001-08-26')), { cycle: 1, mois: 0, jour: 1 })
assert.deepEqual(dateMh(J('2002-09-08')), { cycle: 2, mois: 0, jour: 1 })
assert.deepEqual(dateMh(J('2026-12-20', 23.9)), { cycle: 25, mois: 6, jour: 22 })
assert.equal(texteDateMh(J('2026-12-20')), '22 Limace, cycle 25')
assert.equal(texteDateMh(J('2026-12-27')), 'Mundidey du Rat, cycle 25')
const p = prochainMundidey(J('2026-12-20', 15))
assert.equal(p.w, J('2026-12-27')); assert.equal(p.dans, 7); assert.equal(p.mois, 7)
assert.equal(prochainMundidey(J('2027-07-01')).w, J('2027-07-11'))
assert.equal(prochainMundidey(J('2027-07-01')).mois, 0)
assert.equal(paques(2027), J('2027-03-28'))
assert.equal(iconeDuJour(J('2026-12-25')), 'noel')
assert.equal(iconeDuJour(J('2026-12-27')), 'mundidey')
assert.equal(iconeDuJour(J('2027-07-11')), 'cycle')
assert.equal(iconeDuJour(J('2027-01-08')), 'malchance')
assert.equal(iconeDuJour(J('2026-04-05')), 'pahak')   // Pähäk passe devant le Mundidey
assert.equal(iconeDuJour(J('2026-07-10')), null)      // 13e jour de la Saison du Hum : pas de Sainte Malchance
assert.equal(iconeDuJour(J('2026-12-22')), null)
console.log('OK')
assert.equal((await import('./calendrier.js')).texteProchainMundidey(J('2026-12-20')), 'Prochain Mundidey : Mundidey du Rat, cycle 25, dimanche 27/12/2026, dans 7 jours')
console.log('OK bulle')
