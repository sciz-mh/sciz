// node src/lib/zones.test.js
import assert from 'node:assert/strict'
import { avecCarte, avecChemin, avecContour, boucle, centre, chemin, contour, dedans, deplace, depuisLien, enPolygone, enRond, fusionne, mesure, versLien } from './zones.js'

const rond = Array.from({ length: 60 }, (_, i) => [10 * Math.cos(i / 60 * 6.2), 10 * Math.sin(i / 60 * 6.2)])
const pts = boucle(rond)
assert.ok(pts.length >= 6 && pts.length <= 40)
assert.ok(dedans([0, 0], pts) && !dedans([9.9, 9.9], pts))
assert.ok(Math.hypot(...centre(pts)) < 1)
// Une diagonale, même revenue en arrière, reste un rectangle
const diag = Array.from({ length: 30 }, (_, i) => [i, i * 0.6])
assert.equal(boucle(diag), null)
assert.equal(boucle([...diag, ...[...diag].reverse()]), null)

const rect = { x0: 1, y0: 2, x1: 3, y1: 4, texte: 'a' }
assert.ok(dedans([1, 2], contour(rect)) && !dedans([4, 4], contour(rect)))
const libre = avecContour({ texte: 'é', couleur: '#112233', alpha: 0.4, titre: [1.5, 2], corps: 2 }, [[0.5, 0.5], [5, 1], [3, 6]])
const fleche = { x0: 1, y0: 2, x1: 3, y1: 4, texte: '', fleche: 4 }
const cercle = enRond(rect)
assert.deepEqual(cercle, { x0: 1, y0: 2, x1: 3, y1: 4, texte: 'a', rond: [2, 3, 1.5], forme: contour(rect) })
assert.ok(dedans([2, 4.4], contour(cercle)) && !dedans([3.4, 4.4], contour(cercle)))
assert.equal(enPolygone({ ...cercle, forme: undefined }).pts.length, 8)
assert.deepEqual(enPolygone(enRond(libre)), libre)
assert.deepEqual(enPolygone(deplace(enRond(libre), 2, 1)), deplace(libre, 2, 1))
assert.equal(enPolygone(cercle).rond, undefined)
assert.equal(enRond(libre).pts, undefined)
assert.deepEqual(deplace(deplace(libre, 3, -2), -3, 2), libre)
assert.deepEqual(deplace(cercle, 1, 1).rond, [3, 4, 1.5])
assert.deepEqual(depuisLien(versLien([rect, libre, fleche, cercle])), [rect, libre, fleche, cercle])
const masques = [{ ...rect, cache: true }, { ...fleche, cache: true }]
assert.deepEqual(depuisLien(versLien(masques)), masques)
assert.deepEqual(depuisLien('[[1,2,3,4,"a"]]'), [rect])                       // ancien lien
assert.deepEqual(depuisLien('[[1,2,3,4,"a","",0,{"p":[1,"x",2,3,4,5],"r":[1,2,-3],"a":7,"t":[1],"c":-1}]]'), [rect])   // valeurs douteuses ignorées
assert.deepEqual(depuisLien('{'), [])
// Flèche à nœuds
const coude = avecChemin(fleche, [[0, 0], [4, 0], [4, 8]])
assert.deepEqual(coude, { x0: 0, y0: 0, x1: 4, y1: 8, texte: '', fleche: 4, via: [[4, 0]] })
assert.deepEqual(mesure(chemin(coude)), { long: 12, mi: [4, 2] })
assert.deepEqual(mesure(chemin(fleche)).mi, [2, 3])
assert.deepEqual(mesure([[1, 1], [1, 1]]), { long: 0, mi: [1, 1] })
assert.deepEqual(chemin(deplace(coude, 1, -1)), [[1, -1], [5, -1], [5, 7]])
assert.deepEqual(avecChemin(coude, [[0, 0], [4, 8]]).via, undefined)
assert.deepEqual(depuisLien(versLien([coude])), [coude])
assert.deepEqual(depuisLien('[[0,0,4,8,"","",4,{"v":[4]}],[1,2,3,4,"a","",0,{"v":[4,0]}]]'), [{ x0: 0, y0: 0, x1: 4, y1: 8, texte: '', fleche: 4 }, rect])
// Calque de la carte
const carte = { carte: true }
assert.deepEqual(avecCarte([rect]), [carte, rect])
assert.equal(versLien([carte, rect]), versLien([rect]))
assert.deepEqual(depuisLien(versLien([rect, carte, fleche])), [rect, carte, fleche])
assert.deepEqual(depuisLien(versLien([{ carte: true, cache: true }, rect])), [{ carte: true, cache: true }, rect])
assert.deepEqual(fusionne([rect, carte, fleche], [cercle, carte, rect, libre]), [rect, cercle, carte, fleche, libre])
assert.deepEqual(fusionne([carte, { ...rect, cache: true }], [rect]), [carte, { ...rect, cache: true }])
console.log('zones : ok')
