// Carte 2D : catégories, filtres et regroupement par case. Un élément : { cat, genre, id, nom, x, y, n, vu… }
export const N_MIN = -110 // la borne basse du curseur : « tout ce qui est plus profond » compris
export const TRANCHE_TROUS = 10 // trous visibles jusqu'à cette épaisseur : au-delà, la moitié du Hall serait hachurée
export const VUE_MAX = 100 // cases visibles au plus, dans chaque direction

export const CATEGORIES = [
  { key: 'membres', label: 'Trõlls de la coterie', un: 'trõll de la coterie', des: 'trõlls de la coterie', color: '#2e9e4f', icon: 'user-map-icon' },
  { key: 'trolls', label: 'Autres trõlls', un: 'trõll', des: 'trõlls', color: '#2f6fd0', icon: 'troll-map-icon' },
  { key: 'monstres', label: 'Monstres', un: 'monstre', des: 'monstres', color: '#d0342c', icon: 'monster-map-icon' },
  { key: 'suivants', label: 'Suivants et gowaps', un: 'suivant', des: 'suivants', color: '#9a6b4f', icon: 'follower-map-icon' },
  { key: 'tresors', label: 'Trésors', un: 'trésor', des: 'trésors', color: '#e0a100', icon: 'treasure-map-icon' },
  { key: 'champignons', label: 'Champignons', un: 'champignon', des: 'champignons', color: '#a443c4', icon: 'mushroom-map-icon' },
  { key: 'pieges', label: 'Pièges de la coterie', un: 'piège', des: 'pièges', color: '#e8590c', icon: 'trap', danger: true },
  { key: 'danger', label: 'Puits, geysers, fissures', un: 'puits ou geyser', des: 'puits ou geysers', color: '#7a1f1f', icon: 'place-map-icon', danger: true },
  { key: 'trous', label: 'Trous de météorite', un: 'trou de météorite', des: 'trous de météorite', color: '#7a1f1f', danger: true },
  { key: 'lieux', label: 'Lieux', un: 'lieu', des: 'lieux', color: '#5b6b75', icon: 'place-map-icon', off: true },
  { key: 'tanieres', label: 'Tanières', un: 'tanière', des: 'tanières', color: '#3d4f8a', icon: 'place-map-icon', off: true },
  { key: 'portails', label: 'Portails, téléporteurs', un: 'portail', des: 'portails', color: '#0f8f98', icon: 'saut-de-portail', off: true },
  { key: 'nids', label: 'Nids et terriers', un: 'nid', des: 'nids', color: '#8a8d1f', icon: 'place-map-icon', off: true },
]
export const CAT = Object.fromEntries(CATEGORIES.map((c, i) => [c.key, { ...c, rang: i }]))
const CAT_LIEU = { lieu: 'lieux', taniere: 'tanieres', portail: 'portails', nid: 'nids', danger: 'danger' }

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
    ...d.trolls.map(el('trolls', (o) => (o.membre ? 'membres' : 'trolls'))),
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

/** Trous d'une tranche de profondeur : { cases: Map(clé -> [n…]), masques: vrai si la tranche est trop épaisse } */
export function trousDe (trous, [lo, hi]) {
  const cases = new Map()
  if (hi - lo >= TRANCHE_TROUS) return { cases, masques: true }
  for (let i = 0; i < trous.length; i += 3) {
    const n = trous[i + 2]
    if (n < lo || n > hi || n === 0) continue // en surface, ils sont recouverts de végétation
    const k = cle(trous[i], trous[i + 1])
    if (cases.has(k)) cases.get(k).push(n)
    else cases.set(k, [n])
  }
  return { cases, masques: false }
}

/** Map(clé -> { x, y, els, danger }) */
export function parCase (els) {
  const out = new Map()
  for (const e of els) {
    const k = cle(e.x, e.y)
    let c = out.get(k)
    if (!c) out.set(k, c = { x: e.x, y: e.y, els: [], danger: false })
    c.els.push(e)
    if (CAT[e.cat].danger) c.danger = true
  }
  return out
}

/** Éléments d'une case par catégorie, dans l'ordre de la légende : [[clé, éléments]] */
export function groupes (els) {
  const g = {}
  for (const e of els) (g[e.cat] ||= []).push(e)
  return Object.entries(g).sort((a, b) => CAT[a[0]].rang - CAT[b[0]].rang)
}

export const resume = (els) => groupes(els).map(([k, l]) => `${l.length} ${l.length > 1 ? CAT[k].des : CAT[k].un}`).join(', ')

export function anciennete (min) {
  if (min < 60) return `il y a ${min} min`
  if (min < 1440) return `il y a ${Math.floor(min / 60)} h`
  return `il y a ${Math.floor(min / 1440)} j`
}
