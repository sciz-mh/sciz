// Carte 2D : catégories, filtres et regroupement par case. Un élément : { cat, genre, id, nom, x, y, n, vu… }
import { reactive } from 'vue'

export const N_MIN = -110 // la borne basse du curseur : « tout ce qui est plus profond » compris
export const VUE_MAX = 200 // au dézoom maximum, on voit 200 × 200 cases : de quoi couvrir le Hall entier
export const VUE_DEPART = 100

export const CATEGORIES = [
  { key: 'trolls', label: 'Trõlls', un: 'trõll', des: 'trõlls', color: '#2f6fd0', icon: 'troll-map-icon' },
  { key: 'monstres', label: 'Monstres', un: 'monstre', des: 'monstres', color: '#d0342c', icon: 'monster-map-icon' },
  { key: 'uniques', label: 'Monstres uniques', un: 'monstre unique', des: 'monstres uniques', color: '#e6399b', icon: 'monster-map-icon' },
  { key: 'suivants', label: 'Suivants et gowaps', un: 'suivant', des: 'suivants', color: '#9a6b4f', icon: 'follower-map-icon' },
  { key: 'tresors', label: 'Trésors', un: 'trésor', des: 'trésors', color: '#e0a100', icon: 'treasure-map-icon' },
  { key: 'champignons', label: 'Champignons', un: 'champignon', des: 'champignons', color: '#a443c4', icon: 'mushroom-map-icon' },
  { key: 'pieges', label: 'Pièges', un: 'piège', des: 'pièges', color: '#e8590c', icon: 'trap', danger: true },
  { key: 'danger', label: 'Trous, puits, geysers, fissures', un: 'puits ou geyser', des: 'puits ou geysers', color: '#d62828', icon: 'place-map-icon', danger: true },
  { key: 'portails', label: 'Gares T.G.V., portails, téléporteurs', un: 'gare ou portail', des: 'gares ou portails', color: '#0f8f98', icon: 'saut-de-portail', off: true },
  { key: 'repaires', label: 'Repaires de monstres', un: 'repaire de monstres', des: 'repaires de monstres', color: '#7b8d1f', icon: 'place-map-icon', off: true },
  { key: 'lieux', label: 'Autres lieux', un: 'lieu', des: 'lieux', color: '#5b6b75', icon: 'place-map-icon', off: true },
]
export const CAT = Object.fromEntries(CATEGORIES.map((c, i) => [c.key, { ...c, rang: i }]))
// Un seul filtre pour tous les trõlls, mais ceux de la coterie ont leur couleur sur la carte
CAT.membres = { ...CAT.trolls, un: 'trõll de la coterie', des: 'trõlls de la coterie', color: '#12a150', rang: -1 }
// De même pour les portails créés par la coterie et les pièges qu'elle a posés (les autres : vus par ses membres)
CAT.portailsCoterie = { ...CAT.portails, un: 'portail de la coterie', des: 'portails de la coterie', color: CAT.membres.color, rang: CAT.portails.rang - 0.5 }
CAT.piegesCoterie = { ...CAT.pieges, un: 'piège de la coterie', des: 'pièges de la coterie', color: CAT.membres.color, rang: CAT.pieges.rang - 0.5 }
export const COULEUR_COTERIE = { trolls: CAT.membres.color, portails: CAT.membres.color, pieges: CAT.membres.color }
// Plus visible là où on l'a vu (parti, ou caché) : un fantôme de la couleur de sa catégorie, à part des autres
export const FANTOME = 'Fantome'
for (const k of ['trolls', 'membres', 'monstres', 'uniques', 'suivants']) CAT[k + FANTOME] = { ...CAT[k], un: CAT[k].un + ' plus visible', des: CAT[k].des + ' plus visibles', rang: CAT[k].rang + 20 }
const genreDe = (e) => (e.membre ? 'membres' : e.coterie && CAT[e.cat + 'Coterie'] ? e.cat + 'Coterie' : e.cat) + (e.fantome ? FANTOME : '')
export const couleurDe = (e) => CAT[genreDe(e)].color
const CAT_LIEU = { lieu: 'lieux', transport: 'portails', repaire: 'repaires', danger: 'danger' }

// Catégories de la diplomatie, du plus au moins urgent à voir : celles de la coterie affichée (par défaut ces trois-là)
export const STATUTS_DEFAUT = [{ cle: 'ennemi', label: 'Ennemi', couleur: '#e00022', type: 'ennemi' }, { cle: 'surveille', label: 'À surveiller', couleur: '#f08c00', type: 'ennemi' }, { cle: 'ami', label: 'Ami', couleur: '#1f9d55', type: 'ami' }]
export const STATUTS = reactive({})
export function appliqueStatuts (liste) {
  for (const k of Object.keys(STATUTS)) delete STATUTS[k]
  ;(liste?.length ? liste : STATUTS_DEFAUT).forEach((s, rang) => { STATUTS[s.cle] = { label: s.label, color: s.couleur, type: s.type || 'ennemi', rang } })
}
appliqueStatuts()

/** Ligne de diplomatie d'un élément : lui-même d'abord, puis son espèce avec son âge, son espèce, ou sa guilde */
export function diplomate (lignes) {
  const index = new Map(lignes.map((l) => [l.genre + ':' + plat(l.cible), l]))
  const cherche = (genre, c) => index.get(genre + ':' + plat(c))
  const sortes = lignes.filter((l) => l.genre === 'sortes')   // « Mohrg » : Gros Mohrg, Mohrg Archaïque…
  return (e) => (e.genre === 'trolls' ? cherche('troll', e.id) || (e.guilde_id && cherche('guilde', e.guilde_id))
    : e.genre === 'monstres' ? cherche('monstre', e.id) || cherche('espece', `${e.nom} [${e.age}]`) || cherche('espece', e.nom) || sortes.find((l) => contientMot(e.nom, l.cible))
      : null) || null
}
/** Le nom contient ce mot (ou ces mots), entier : « Gros Mohrg » contient « Mohrg », pas « Mohrgette » */
export const contientMot = (nom, mot) => new RegExp(`(?<![a-z0-9])${plat(mot).trim().replace(/[^a-z0-9 ]/g, '\\$&')}(?![a-z0-9])`).test(plat(nom))

export const plat = (s) => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
export const cle = (x, y) => x * 10000 + y

/** Liche, Balrog, Sidoine, Hydre, Beholder et leurs variantes (Grosse Liche, Hydre Gargantuesque…), pas les zombis nommés d'après eux */
export const estUnique = (nom) => /(^|\s)(liche|balrog|sidoine|hydre|beholder)(\s|$)/i.test(nom || '') && !/^zombi/i.test(nom)

// Carte communautaire : seulement ce que tout le monde peut connaître. Les portails de téléportation ne sont connus que des coteries
export const COMMUNES = ['monstres', 'uniques', 'danger', 'portails', 'repaires', 'lieux']
export const lieuCommun = (e) => !/^(Portail(?! Démoniaque)|Sortie de Portail)/.test(e.nom)

/** Éléments de la coterie (réponse de /carte/<id>) */
export function elementsCoterie (d) {
  const el = (genre, cat) => (o) => ({ ...o, genre, par: d.noms?.[o.par] || null, cat: typeof cat === 'function' ? cat(o) : cat, cherche: plat([o.nom, o.age, o.tag, o.guilde, o.race, o.type, o.id, o.fantome && 'fantome'].filter(Boolean).join(' ')) })
  return [
    ...d.trolls.map(el('trolls', 'trolls')),
    ...d.monstres.map(el('monstres', (o) => (o.suivant ? 'suivants' : estUnique(o.nom) ? 'uniques' : 'monstres'))),
    ...d.tresors.map(el('tresors', 'tresors')),
    ...d.champignons.map(el('champignons', 'champignons')),
    ...d.pieges.map(el('pieges', 'pieges')),
  ]
}

/** Lieux publics (réponse de /carte/lieux) */
export const elementsLieux = (d) => d.lieux.map(([id, nom, genre, x, y, n]) => ({ genre: 'lieux', cat: CAT_LIEU[d.genres[genre]] || 'lieux', id, nom: d.noms[nom], x, y, n, vu: 0, cherche: plat(d.noms[nom] + ' ' + id) }))

/** Un élément passe-t-il les filtres ? Niveau et famille ne concernent que les monstres */
// Entre guillemets : ces mots-là, entiers et à la suite (« "rat" » ne trouve pas « cratérien »)
const motsDe = (texte) => (plat(texte).match(/"[^"]*"|[^\s"]+/g) || []).filter((m) => m !== '""').map((m) => {
  if (m[0] !== '"') return (t) => t.includes(m)
  const exact = new RegExp(`(?<![a-z0-9])${m.slice(1, -1).trim().replace(/[^a-z0-9 ]/g, '\\$&')}(?![a-z0-9])`)
  return (t) => exact.test(t)
})

/**
 * Filtre des éléments. Critères de recherche : chacun veut tous ses mots (ET), il suffit d'un critère (OU).
 * Une catégorie figée s'affiche sans filtre de recherche, de niveau ni de famille (la profondeur s'applique).
 */
export function filtre ({ cats, figees = new Set(), n, criteres = [], nivMin, nivMax, familles }) {
  const liste = criteres.map(motsDe).filter((m) => m.length)
  const lo = n[0] <= N_MIN ? -Infinity : n[0]
  const hi = n[1] >= 0 ? Infinity : n[1]
  const trouve = (e) => !liste.length || liste.some((mots) => mots.every((m) => m(e.cherche)))
  const parNiveau = nivMin !== null || nivMax !== null
  return (e) => cats.has(e.cat) && e.n >= lo && e.n <= hi && (figees.has(e.cat) || (trouve(e) &&
    (e.genre !== 'monstres' || (
      (!parNiveau || (e.niv !== null && e.niv[1] >= (nivMin ?? -Infinity) && e.niv[0] <= (nivMax ?? Infinity))) &&
      (!familles.length || familles.includes(e.famille))))))
}

/** Recherche : un numéro entier désigne son élément ; sinon tous les mots, comme dans le filtre */
export function chercheDans (els, texte) {
  const id = Number(texte.trim().match(/^#?(\d+)$/)?.[1])
  const exact = id ? els.filter((e) => e.id === id) : []
  if (exact.length) return exact
  const mots = motsDe(texte)
  return mots.length ? els.filter((e) => mots.every((m) => m(e.cherche))) : []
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

const R_MAX = 34
/**
 * Tas d'éléments pour la carte dézoomée, à t pixels par case : [{ x, y, r, cases, els, gr }], r étant le rayon en pixels.
 * Un tas grossit avec son nombre d'éléments, doucement et jusqu'à une limite : sinon les plus gros avaleraient toute la carte. Deux tas qui se toucheraient n'en font qu'un.
 */
export function amas (cases, t, echelle = 1) {
  const rayon = (n) => echelle * Math.min(R_MAX, 11 + 3 * Math.log(n))
  const unis = (a, b) => {
    const n = a.n + b.n
    a.x = (a.x * a.n + b.x * b.n) / n; a.y = (a.y * a.n + b.y * b.n) / n
    a.n = n; a.r = rayon(n); a.cases.push(...b.cases)
  }
  // Les cases voisines d'abord, par carrés d'environ une icône, puis les tas qui se touchent, les plus gros en premier
  const cote = 2 * rayon(1) / t
  const grille = new Map()
  for (const c of cases.values()) {
    const n = c.els.filter((e) => !CAT[e.cat].danger).length // pièges, puits, geysers : hachures à leur place exacte, jamais dans un tas
    if (!n) continue
    const k = cle(Math.floor(c.x / cote), Math.floor(c.y / cote))
    const seul = { x: c.x, y: c.y, n, r: rayon(n), cases: [c] }
    if (grille.has(k)) unis(grille.get(k), seul)
    else grille.set(k, seul)
  }
  let tas = [...grille.values()]
  for (let change = true; change;) {
    change = false
    tas.sort((a, b) => b.n - a.n)
    // Rangés par carrés assez grands pour que deux tas qui se touchent soient toujours dans des carrés voisins
    const large = (2 * R_MAX * echelle + 3) / t
    const rang = (v) => Math.floor(v / large)
    const voisins = new Map()
    for (const a of tas) { const k = cle(rang(a.x), rang(a.y)); if (voisins.has(k)) voisins.get(k).push(a); else voisins.set(k, [a]) }
    for (const a of tas) {
      if (!a.n) continue
      const [cx, cy] = [rang(a.x), rang(a.y)]
      for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {
        for (const b of voisins.get(cle(cx + i, cy + j)) || []) {
          if (b !== a && b.n && Math.hypot(a.x - b.x, a.y - b.y) * t < a.r + b.r + 3) { unis(a, b); b.n = 0; change = true }
        }
      }
    }
    tas = tas.filter((a) => a.n)
  }
  return tas.map(({ x, y, r, cases }) => {
    const els = cases.flatMap((c) => c.els).filter((e) => !CAT[e.cat].danger)
    return { x, y, r, cases, els, gr: groupes(els) }
  })
}

export const niveau = (e) => (e.niv == null ? '' : 'niv. ' + (Array.isArray(e.niv) ? (e.niv[0] === e.niv[1] ? e.niv[0] : `${e.niv[0]} à ${e.niv[1]}`) : e.niv))
export const resume = (els) => groupes(els).map(([k, l]) => `${l.length} ${l.length > 1 ? CAT[k].des : CAT[k].un}`).join(', ')

/** Heure exacte d'une observation : `heure` est celle du chargement (sans fuseau, comme le serveur), `vu` les minutes écoulées */
export function vuLe (heure, vu) {
  const [, m, j, h, mn] = new Date(Date.parse(heure.slice(0, 16) + ':00Z') - vu * 60000).toISOString().match(/-(\d\d)-(\d\d)T(\d\d):(\d\d)/)
  return `le ${j}/${m} à ${h}h${mn}`
}
/** La même, et par qui si on le sait */
export const vuParLe = (heure, e) => vuLe(heure, e.vu) + (e.par ? ' par ' + e.par : '')
export function anciennete (min) {
  if (min < 60) return `il y a ${min} min`
  if (min < 1440) return `il y a ${Math.floor(min / 60)} h`
  return `il y a ${Math.floor(min / 1440)} j`
}
