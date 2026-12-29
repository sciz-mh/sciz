// Annotations de la carte, en cases (le centre d'une case est entier, ses bords à ± 0,5).
// { x0, y0, x1, y1, texte, couleur?, alpha?, fleche?, pts?, rond?, forme?, titre?, corps? } : zone rectangulaire, cases incluses ; fleche : flèche de 0 à 1, sa pointe côté 1 (1), côté 0 (2) des deux (3) ou d'aucun (4) ;
// pts : contour libre [[x, y]], rond : cercle [x, y, rayon] (x0..y1 est alors leur cadre), forme : son contour d'avant ; titre : centre [x, y] du texte déplacé ; corps : hauteur du texte agrandi ; cache : calque masqué ; via : nœuds [[x, y]] d'une flèche entre ses bouts.
// L'ordre de la liste est celui du dessin : la dernière est devant. { carte: true, cache? } y tient la place du quadrillage et des entités.

export const COULEUR = '#8c2f39' // la couleur de SCIZ, celle d'une annotation sans couleur

export const demi = (v) => Math.round(v * 2) / 2
/** La liste avec le calque de la carte : derrière tout, s'il n'y est pas */
export const avecCarte = (l) => (l.some((z) => z.carte) ? l : [{ carte: true }, ...l])
/** Ajoute les annotations d'un lien, chacune du même côté de la carte que dans ce lien ; celles déjà là ne sont pas doublées */
export function fusionne (miennes, recues) {
  const [a, b] = [miennes, recues].map(avecCarte)
  const connues = new Set(a.map((z) => versLien([{ ...z, cache: false }])))
  const neuves = b.map((z) => (z.carte || !connues.has(versLien([z])) ? z : null))
  const [i, j] = [a, b].map((l) => l.findIndex((z) => z.carte))
  return [...a.slice(0, i), ...neuves.slice(0, j), ...a.slice(i), ...neuves.slice(j + 1)].filter(Boolean)
}

/** Les nœuds d'une flèche, bouts compris, et la même flèche avec d'autres nœuds */
export const chemin = (z) => [[z.x0, z.y0], ...(z.via || []), [z.x1, z.y1]]
export function avecChemin ({ via, ...z }, pts) {
  const milieu = pts.slice(1, -1)
  return { ...z, x0: pts[0][0], y0: pts[0][1], x1: pts.at(-1)[0], y1: pts.at(-1)[1], ...(milieu.length ? { via: milieu } : {}) }
}
/** Longueur d'une flèche et le point à mi-chemin, où va son titre */
export function mesure (pts) {
  const longs = pts.slice(1).map((q, i) => Math.hypot(q[0] - pts[i][0], q[1] - pts[i][1]))
  const long = longs.reduce((a, b) => a + b, 0)
  let reste = long / 2; let i = 0
  while (i < longs.length - 1 && reste > longs[i]) reste -= longs[i++]
  const k = longs[i] ? reste / longs[i] : 0
  return { long, mi: [0, 1].map((c) => pts[i][c] + k * (pts[i + 1][c] - pts[i][c])) }
}
const TOUR = Array.from({ length: 64 }, (_, i) => [Math.cos(i * Math.PI / 32), Math.sin(i * Math.PI / 32)])
export const contour = (z) => (z.rond ? TOUR.map(([c, s]) => [z.rond[0] + c * z.rond[2], z.rond[1] + s * z.rond[2]]) : z.pts) || [[z.x0 - 0.5, z.y1 + 0.5], [z.x1 + 0.5, z.y1 + 0.5], [z.x1 + 0.5, z.y0 - 0.5], [z.x0 - 0.5, z.y0 - 0.5]]

/** La même zone avec ce contour, et son cadre */
export function avecContour (z, pts) {
  const xs = pts.map((p) => p[0]); const ys = pts.map((p) => p[1])
  return { ...z, pts, x0: Math.round(Math.min(...xs)), y0: Math.round(Math.min(...ys)), x1: Math.round(Math.max(...xs)), y1: Math.round(Math.max(...ys)) }
}

/** La même zone en cercle, et son cadre */
export function avecRond ({ pts, ...z }, rond) {
  const [x, y, r] = rond
  const [x0, y0] = [Math.round(x - r + 0.5), Math.round(y - r + 0.5)]
  return { ...z, rond, x0, y0, x1: Math.max(x0, Math.round(x + r - 0.5)), y1: Math.max(y0, Math.round(y + r - 0.5)) }
}
/** Le cercle au centre de la zone, de la même taille à peu près */
export function enRond (z) {
  const pts = contour(z); const ecart = (k) => Math.max(...pts.map((p) => p[k])) - Math.min(...pts.map((p) => p[k]))
  return avecRond({ ...z, forme: pts }, [...centre(pts).map(demi), Math.max(0.5, demi((ecart(0) + ecart(1)) / 4))])
}
/** Un cercle en polygone : sa forme d'avant, sinon huit angles */
export const enPolygone = ({ rond, forme, ...z }) => avecContour(z, forme || contour({ rond }).filter((_, i) => i % 8 === 0).map((p) => p.map(demi)))
export function deplace (z, dx, dy) {
  const d = ([x, y, ...reste]) => [x + dx, y + dy, ...reste]
  return { ...z, x0: z.x0 + dx, x1: z.x1 + dx, y0: z.y0 + dy, y1: z.y1 + dy, ...(z.pts ? { pts: z.pts.map(d) } : {}), ...(z.via ? { via: z.via.map(d) } : {}), ...(z.rond ? { rond: d(z.rond) } : {}), ...(z.forme ? { forme: z.forme.map(d) } : {}), ...(z.titre ? { titre: d(z.titre).map((v) => Math.round(v * 10) / 10) } : {}) }
}

const aire = (pts) => pts.reduce((s, [x, y], i) => { const [u, v] = pts[(i + 1) % pts.length]; return s + x * v - u * y }, 0) / 2

/** Centre de gravité, où va le titre d'une forme libre */
export function centre (pts) {
  const a = aire(pts)
  if (Math.abs(a) < 0.01) return [0, 1].map((k) => pts.reduce((s, p) => s + p[k], 0) / pts.length)
  return [0, 1].map((k) => pts.reduce((s, p, i) => { const q = pts[(i + 1) % pts.length]; return s + (p[k] + q[k]) * (p[0] * q[1] - q[0] * p[1]) }, 0) / (6 * a))
}

export function dedans ([x, y], pts) {
  let oui = false
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [ax, ay] = pts[i]; const [bx, by] = pts[j]
    if ((ay > y) !== (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax) oui = !oui
  }
  return oui
}

export function distanceSegment ([x, y], [ax, ay], [bx, by]) {
  const k = Math.min(1, Math.max(0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2 || 1)))
  return Math.hypot(x - ax - k * (bx - ax), y - ay - k * (by - ay))
}

// Douglas-Peucker : ne garde que les points qui s'écartent du trait
function simplifie (pts, tol) {
  if (pts.length < 3) return pts
  let loin = 0; let k = 0
  for (let i = 1; i < pts.length - 1; i++) { const d = distanceSegment(pts[i], pts[0], pts.at(-1)); if (d > loin) { loin = d; k = i } }
  return loin <= tol ? [pts[0], pts.at(-1)] : [...simplifie(pts.slice(0, k + 1), tol).slice(0, -1), ...simplifie(pts.slice(k), tol)]
}

/** Contour d'un tracé qui revient à son départ en entourant quelque chose, sinon null (le tracé est alors un rectangle) */
export function boucle (chemin, tol = 0.5) {
  if (chemin.length < 8) return null
  const xs = chemin.map((p) => p[0]); const ys = chemin.map((p) => p[1])
  const l = Math.max(...xs) - Math.min(...xs); const h = Math.max(...ys) - Math.min(...ys)
  const [a, b] = [chemin[0], chemin.at(-1)]
  if (l < 1.5 || h < 1.5 || Math.hypot(a[0] - b[0], a[1] - b[1]) > 0.25 * Math.hypot(l, h) || Math.abs(aire(chemin)) < 0.2 * l * h) return null
  // Fermé : on coupe au point le plus loin du départ, sinon le trait de référence serait un point
  let k = 0; let loin = 0
  chemin.forEach((p, i) => { const d = Math.hypot(p[0] - a[0], p[1] - a[1]); if (d > loin) { loin = d; k = i } })
  let pts
  for (let t = tol; ; t *= 1.5) {
    pts = [...simplifie(chemin.slice(0, k + 1), t).slice(0, -1), ...simplifie([...chemin.slice(k), a], t).slice(0, -1)].map((p) => p.map(demi))
    pts = pts.filter((p, i) => { const q = pts[(i + 1) % pts.length]; return p[0] !== q[0] || p[1] !== q[1] })
    if (pts.length <= POINTS_MAX) break
  }
  return pts.length >= 3 ? pts : null
}
export const POINTS_MAX = 40

// --- Lien partagé : [x0, y0, x1, y1, texte, couleur, fleche, { p, r, f, a, t, c, h, v }], la fin seulement si elle sert ; la carte : { m: 1 }, sauf à sa place habituelle ---
export const versLien = (zones) => JSON.stringify(zones.filter((z, i) => !z.carte || i > 0 || z.cache).map((z) => {
  if (z.carte) return [0, 0, 0, 0, '', '', 0, { m: 1, ...(z.cache ? { h: 1 } : {}) }]
  const plus = { ...(z.pts ? { p: z.pts.flat() } : {}), ...(z.rond ? { r: z.rond } : {}), ...(z.forme ? { f: z.forme.flat() } : {}), ...(z.alpha !== undefined ? { a: z.alpha } : {}), ...(z.titre ? { t: z.titre } : {}), ...(z.corps ? { c: z.corps } : {}), ...(z.cache ? { h: 1 } : {}), ...(z.via ? { v: z.via.flat() } : {}) }
  const fin = Object.keys(plus).length ? [plus] : []
  return [z.x0, z.y0, z.x1, z.y1, z.texte, ...(z.couleur || z.fleche || fin.length ? [z.couleur || ''] : []), ...(z.fleche || fin.length ? [z.fleche || 0] : []), ...fin]
}))

const nombres = (l, min, max) => Array.isArray(l) && l.length >= min && l.length <= max && l.every((v) => Number.isFinite(v) && Math.abs(v) <= 1000)
const estContour = (l) => nombres(l, 6, 2 * POINTS_MAX) && l.length % 2 === 0
const paires = (l) => l.flatMap((v, i) => (i % 2 ? [] : [[v, l[i + 1]]]))
export function depuisLien (t) {
  try {
    return JSON.parse(t || '[]').filter((z) => z.length >= 5 && z.slice(0, 4).every(Number.isInteger)).map(([x0, y0, x1, y1, texte, couleur, fleche, plus]) => {
      const { p, r, f, a, t: titre, c, h, v, m } = plus || {}
      if (m) return { carte: true, ...(h ? { cache: true } : {}) }
      const z = { x0, y0, x1, y1, texte: String(texte || '').slice(0, 200), ...(/^#[0-9a-f]{6}$/i.test(couleur) ? { couleur } : {}), ...(fleche ? { fleche: [2, 3, 4].includes(fleche) ? fleche : 1 } : {}),
        ...(a >= 0 && a <= 1 ? { alpha: Number(a) } : {}), ...(nombres(titre, 2, 2) ? { titre } : {}), ...(c > 0 && c <= 100 ? { corps: Number(c) } : {}), ...(h ? { cache: true } : {}), ...(fleche && nombres(v, 2, 2 * POINTS_MAX) && v.length % 2 === 0 ? { via: paires(v.map(Math.round)) } : {}) }
      if (!fleche && nombres(r, 3, 3) && r[2] > 0) return avecRond(estContour(f) ? { ...z, forme: paires(f) } : z, r)
      return !fleche && estContour(p) ? avecContour(z, paires(p)) : z
    })
  } catch { return [] }
}
