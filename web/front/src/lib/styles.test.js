// node web/front/src/lib/styles.test.js
import assert from 'node:assert'
import { force, principaux, STYLES } from './styles.js'
assert.equal(new Set(STYLES.map((s) => s.cle)).size, 13)
assert.equal(force([5, 1, 40]), 100)
assert.equal(force([5, 40, 40]), 2.5)
assert.equal(force(undefined), 0)
assert.deepEqual(principaux({ frappe: [900, 50, 100], soin: [20, 5, 10], voyage: [3, 40, 40] }).map((s) => s.cle), ['soin', 'frappe', 'voyage'])
console.log('OK')
