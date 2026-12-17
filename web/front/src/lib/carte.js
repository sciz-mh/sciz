// Carte 2D : catégories, filtres et regroupement par case. Un élément : { cat, genre, id, nom, x, y, n, vu… }
export const N_MIN = -110 // la borne basse du curseur : « tout ce qui est plus profond » compris
export const VUE_MAX = 200 // au dézoom maximum, on voit tout le Hall : de -100 à 100 sur les deux axes
export const VUE_DEPART = 100

export const CATEGORIES = [
  { key: 'trolls', label: 'Trõlls', un: 'trõll', des: 'trõlls', color: '#2f6fd0', icon: 'troll-map-icon' },
  { key: 'monstres', label: 'Monstres', un: 'monstre', des: 'monstres', color: '#d0342c', icon: 'monster-map-icon' },
  { key: 'suivants', label: 'Suivants et gowaps', un: 'suivant', des: 'suivants', color: '#9a6b4f', icon: 'follower-map-icon' },
  { key: 'tresors', label: 'Trésors', un: 'trésor', des: 'trésors', color: '#e0a100', icon: 'treasure-map-icon' },
  { key: 'champignons', label: 'Champignons', un: 'champignon', des: 'champignons', color: '#a443c4', icon: 'mushroom-map-icon' },
  { key: 'pieges', label: 'Pièges de la coterie', un: 'piège', des: 'pièges', color: '#e8590c', icon: 'trap', danger: true },
  { key: 'danger', label: 'Trous, puits, geysers, fissures', un: 'puits ou geyser', des: 'puits ou geysers', color: '#d62828', icon: 'place-map-icon', danger: true },
  { key: 'portails', label: 'Gares T.G.V., portails, téléporteurs', un: 'gare ou portail', des: 'gares ou portails', color: '#0f8f98', icon: 'saut-de-portail', off: true },
  { key: 'repaires', label: 'Repaires de monstres', un: 'repaire de monstres', des: 'repaires de monstres', color: '#7b8d1f', icon: 'place-map-icon', off: true },
  { key: 'lieux', label: 'Autres lieux', un: 'lieu', des: 'lieux', color: '#5b6b75', icon: 'place-map-icon', off: true },
]
export const CAT = Object.fromEntries(CATEGORIES.map((c, i) => [c.key, { ...c, rang: i }]))
// Un seul filtre pour tous les trõlls, mais ceux de la coterie ont leur couleur sur la carte
CAT.membres = { ...CAT.trolls, un: 'trõll de la coterie', des: 'trõlls de la coterie', color: '#12a150', rang: -1 }
const genreDe = (e) => (e.membre ? 'membres' : e.cat)
export const couleurDe = (e) => CAT[genreDe(e)].color
const CAT_LIEU = { lieu: 'lieux', transport: 'portails', repaire: 'repaires', danger: 'danger' }

// Diplomatie de la coterie : du plus au moins urgent à voir
export const STATUTS = {
  ennemi: { label: 'Ennemi', color: '#e00022', rang: 0 },
  surveille: { label: 'À surveiller', color: '#f08c00', rang: 1 },
  ami: { label: 'Ami', color: '#1f9d55', rang: 2 },
}

/** Ligne de diplomatie d'un élément : lui-même d'abord, puis son espèce avec son âge, son espèce, ou sa guilde */
export function diplomate (lignes) {
  const index = new Map(lignes.map((l) => [l.genre + ':' + plat(l.cible), l]))
  const cherche = (genre, c) => index.get(genre + ':' + plat(c))
  return (e) => (e.genre === 'trolls' ? cherche('troll', e.id) || (e.guilde_id && cherche('guilde', e.guilde_id))
    : e.genre === 'monstres' ? cherche('monstre', e.id) || cherche('espece', `${e.nom} [${e.age}]`) || cherche('espece', e.nom)
      : null) || null
}

export const plat = (s) => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
export const cle = (x, y) => x * 10000 + y

/** Éléments de la coterie (réponse de /carte/<id>) */
export function elementsCoterie (d) {
  const el = (genre, cat) => (o) => ({ ...o, genre, cat: typeof cat === 'function' ? cat(o) : cat, cherche: plat([o.nom, o.age, o.tag, o.guilde, o.race, o.type, o.id].filter(Boolean).join(' ')) })
  return [
    ...d.trolls.map(el('trolls', 'trolls')),
    ...d.monstres.map(el('monstres', (o) => (o.suivant ? 'suivants' : 'monstres'))),
    ...d.tresors.map(el('tresors', 'tresors')),
    ...d.champignons.map(el('champignons', 'champignons')),
    ...d.pieges.map(el('pieges', 'pieges')),
  ]
}

/** Lieux publics (réponse de /carte/lieux) */
export const elementsLieux = (d) => d.lieux.map(([id, nom, genre, x, y, n]) => ({ genre: 'lieux', cat: CAT_LIEU[d.genres[genre]] || 'lieux', id, nom: d.noms[nom], x, y, n, vu: 0, cherche: plat(d.noms[nom] + ' ' + id) }))

/** Un élément passe-t-il les filtres ? Niveau et famille ne concernent que les monstres */
export function filtre ({ cats, n, recherche, nivMin, nivMax, familles }) {
  const mots = plat(recherche).split(/\s+/).filter(Boolean)
  const lo = n[0] <= N_MIN ? -Infinity : n[0]
  const hi = n[1] >= 0 ? Infinity : n[1]
  const parNiveau = nivMin !== null || nivMax !== null
  return (e) => cats.has(e.cat) && e.n >= lo && e.n <= hi && mots.every((m) => e.cherche.includes(m)) &&
    (e.genre !== 'monstres' || (
      (!parNiveau || (e.niv !== null && e.niv[1] >= (nivMin ?? -Infinity) && e.niv[0] <= (nivMax ?? Infinity))) &&
      (!familles.length || familles.includes(e.famille))))
}

/** Puits de météorite qui traversent la tranche de profondeur : Map(clé -> N du fond). En surface, ils sont recouverts */
export const trousDe = (trous, [lo, hi]) => new Map(trous.filter(([, , fond]) => lo < 0 && hi >= fond).map(([x, y, fond]) => [cle(x, y), fond]))

/** Map(clé -> { x, y, els, danger: 'pieges' | 'danger' | null }) */
export function parCase (els) {
  const out = new Map()
  for (const e of els) {
    const k = cle(e.x, e.y)
    let c = out.get(k)
    if (!c) out.set(k, c = { x: e.x, y: e.y, els: [], danger: null })
    c.els.push(e)
    if (CAT[e.cat].danger && c.danger !== 'pieges') c.danger = e.cat // un piège passe avant un trou
  }
  return out
}

/** Éléments d'une case par catégorie, dans l'ordre de la légende : [[clé, éléments]] */
export function groupes (els) {
  const g = {}
  for (const e of els) (g[genreDe(e)] ||= []).push(e)
  return Object.entries(g).sort((a, b) => CAT[a[0]].rang - CAT[b[0]].rang)
}

/** Coin haut gauche de la zone de b × b cases qui contient x / y (calée sur le quadrillage) */
export const coinZone = (x, y, b) => ({ x: Math.floor(x / b) * b, y: Math.ceil(y / b) * b })
export const nomCase = ({ x, y, b }) => (b ? `${x} à ${x + b - 1} / ${y - b + 1} à ${y}` : `${x} / ${y}`)
export const dansZone = (z, x, y) => x >= z.x && x < z.x + z.b && y <= z.y && y > z.y - z.b

/** Cases regroupées en zones de b × b : Map(clé du coin -> { x, y, mx, my, n, els, gr }), mx / my étant le milieu de ses n cases occupées */
export function amas (cases, b) {
  const out = new Map()
  for (const c of cases.values()) {
    const z = coinZone(c.x, c.y, b)
    const k = cle(z.x, z.y)
    let a = out.get(k)
    if (!a) out.set(k, a = { ...z, mx: 0, my: 0, n: 0, els: [] })
    a.mx += c.x; a.my += c.y; a.n++
    for (const e of c.els) a.els.push(e)
  }
  for (const a of out.values()) { a.mx /= a.n; a.my /= a.n; a.gr = groupes(a.els).map(([k, l]) => [k, l.length, l.reduce((m, e) => Math.min(m, e.vu ?? 0), Infinity)]) }
  return out
}

export const resume = (els) => groupes(els).map(([k, l]) => `${l.length} ${l.length > 1 ? CAT[k].des : CAT[k].un}`).join(', ')

export function anciennete (min) {
  if (min < 60) return `il y a ${min} min`
  if (min < 1440) return `il y a ${Math.floor(min / 60)} h`
  return `il y a ${Math.floor(min / 1440)} j`
}
