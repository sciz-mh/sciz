// Trajets dans le Hall : à pied, par T.G.V. et par portail. Trous, puits, geysers et pièges sont toujours évités.
// Une position : { x, y, n } avec n négatif sous terre. Coûts vérifiés sur 60 000 déplacements réels.
export const PA_TGV = 6
export const PA_PORTAIL = 4
export const DISSUASIF = 20000 // à partir de ce prix public, la station est fermée au public
const BORD = 125
const FOND = 130

const haut = (a, b) => Math.max(Math.abs(a.x - b.x), Math.abs(a.y - b.y))

/**
 * PA minimum entre deux positions, sans obstacle. Avec Déplacement Éclair : 1 PA par case, 2 si la profondeur change,
 * 1 PA pour deux cases en surface. Sans : 1 PA de plus par déplacement.
 */
export function pas (a, b, de) {
  const h = haut(a, b)
  const v = Math.abs(a.n - b.n)
  const direct = 2 * v + Math.max(0, h - v) + (de ? 0 : Math.max(h, v))
  const monte = Math.abs(a.n) + Math.abs(b.n) // passer par la surface, où l'on va deux fois plus vite
  return Math.min(direct, (de ? 2 : 3) * monte + Math.max(0, h - monte) * (de ? 0.5 : 1))
}

/** Prix public d'un T.G.V. en GG, hors diplomaties de guilde. Formule retrouvée sur 356 stations */
export function prixTgv (a, b) {
  const d = Math.max(Math.abs(a.x - b.x), Math.abs(a.y - b.y), 2 * Math.abs(a.n - b.n))
  const tranche = (lo, hi) => Math.max(0, Math.min(d, hi) - lo)
  const base = 10 * tranche(0, 50) + 7.5 * tranche(50, 100) + 5 * tranche(100, 150) + 2.5 * tranche(150, 200) + tranche(200, Infinity)
  return Math.floor(base * a.facteur * b.facteur + 1e-6) + a.prix + b.prix
}

// --- Marche case par case ---
const cle3 = (x, y, n) => ((x + BORD) * 251 + (y + BORD)) * 131 - n

export function terrain (occupees, dangers, trous) {
  const dedans = new Map(trous.map(([x, y, fond]) => [x * 1000 + y, fond]))
  const interdit = new Set(dangers.map((d) => cle3(d.x, d.y, d.n)))
  return {
    occupee: new Set(occupees.map((o) => cle3(o.x, o.y, o.n))),
    danger: (x, y, n) => interdit.has(cle3(x, y, n)) || (n < 0 && n >= (dedans.get(x * 1000 + y) ?? 1)), // en surface, un trou est recouvert
  }
}

/** Plus court chemin réel : évite les cases dangereuses, compte 1 PA de plus pour quitter une case occupée. null si introuvable */
export function marche (a, b, t, de) {
  const reste = (x, y, n) => pas({ x, y, n }, b, de)
  const vus = new Map([[cle3(a.x, a.y, a.n), { g: 0, de: null, x: a.x, y: a.y, n: a.n }]])
  // Entre chemins de même coût : celui qui s'écarte le moins de la ligne droite
  const long = Math.hypot(b.x - a.x, b.y - a.y) || 1
  const ecart = (x, y) => Math.abs((b.x - a.x) * (y - a.y) - (b.y - a.y) * (x - a.x)) / long
  // Tas binaire trié par coût estimé, puis par ce qui reste à faire
  const tas = [[reste(a.x, a.y, a.n), reste(a.x, a.y, a.n), cle3(a.x, a.y, a.n), 0]]
  const avant = (p, q) => p[0] < q[0] || (p[0] === q[0] && p[1] < q[1])
  const pousse = (e) => {
    let i = tas.push(e) - 1
    for (let p; i > 0 && avant(tas[i], tas[p = (i - 1) >> 1]); i = p) [tas[i], tas[p]] = [tas[p], tas[i]]
  }
  const tire = () => {
    const tete = tas[0]
    const fin = tas.pop()
    if (tas.length) {
      tas[0] = fin
      for (let i = 0, c; (c = 2 * i + 1) < tas.length; i = c) {
        if (c + 1 < tas.length && avant(tas[c + 1], tas[c])) c++
        if (!avant(tas[c], tas[i])) break
        ;[tas[i], tas[c]] = [tas[c], tas[i]]
      }
    }
    return tete
  }
  const but = cle3(b.x, b.y, b.n)
  for (let tours = 0; tas.length && tours < 200000; tours++) {
    const [, , k, g] = tire()
    const c = vus.get(k)
    if (g > c.g) continue // une meilleure arrivée sur cette case a déjà été traitée
    if (k === but) {
      const cases = []
      for (let p = c; p; p = p.de) cases.push({ x: p.x, y: p.y, n: p.n })
      return { pa: Math.ceil(c.g), cases: cases.reverse() }
    }
    const quitte = t.occupee.has(k) ? 1 : 0
    for (let dn = -1; dn <= 1; dn++) {
      const n = c.n + dn
      if (n > 0 || n < -FOND) continue
      const cout = (dn ? 2 : c.n === 0 ? (de ? 0.5 : 0) : 1) + (de ? 0 : 1) + quitte
      for (let dx = -1; dx <= 1; dx++) {
        for (let dy = -1; dy <= 1; dy++) {
          if (!dx && !dy && !dn) continue
          const x = c.x + dx
          const y = c.y + dy
          if (Math.abs(x) > BORD || Math.abs(y) > BORD) continue
          const kk = cle3(x, y, n)
          if (kk !== but && t.danger(x, y, n)) continue
          const gg = c.g + cout
          const deja = vus.get(kk)
          if (deja && deja.g <= gg) continue
          vus.set(kk, { g: gg, de: c, x, y, n })
          const r = reste(x, y, n)
          pousse([gg + r, r + ecart(x, y) / 1000, kk, gg])
        }
      }
    }
  }
  return null
}

// --- Enchaînement des portails ---
/**
 * PA pour atteindre chaque portail depuis `o` (ou, à l'envers, pour aller de chaque portail à `o`).
 * Renvoie [{ p: position de départ suivante, pa, via: portail, suite }], `o` compris.
 */
function portee (o, portails, de, envers) {
  const fini = [{ p: o, pa: 0, via: null, suite: null }]
  const reste = portails.map((r) => ({ r, pa: Infinity, suite: null }))
  let dernier = fini[0]
  while (reste.length) {
    let m = 0
    reste.forEach((e, i) => {
      // à l'endroit : de la sortie du précédent à mon entrée ; à l'envers : de ma sortie à l'entrée du suivant
      const pa = dernier.pa + PA_PORTAIL + (envers ? pas(e.r.sortie, dernier.p, de) : pas(dernier.p, e.r.entree, de))
      if (pa < e.pa) { e.pa = pa; e.suite = dernier }
      if (e.pa < reste[m].pa) m = i
    })
    const [e] = reste.splice(m, 1)
    dernier = { p: envers ? e.r.entree : e.r.sortie, pa: e.pa, via: e.r, suite: e.suite }
    fini.push(dernier)
  }
  return fini
}

function meilleur (points, cible, de) {
  let m = null
  for (const e of points) {
    const pa = e.pa + pas(e.p, cible, de)
    if (!m || pa < m.pa) m = { pa, e }
  }
  return m
}

/**
 * Trajets possibles, du plus rapide au moins cher : [{ pa, gg, etapes: [{ type, pa, gg, de, a, cases, … }] }].
 * Au plus un T.G.V. par trajet : toutes les stations se rejoignent en un voyage.
 * shortcut: le choix des portails ignore les obstacles, comptés ensuite case par case ; à revoir si les cases occupées deviennent nombreuses.
 */
export function trajets (depart, arrivee, { de = true, stations = [], portails = [], terrain: t, budget = null }) {
  const aller = portee(depart, portails, de, false)
  const retour = portee(arrivee, portails, de, true)
  const choix = []
  const sans = meilleur(aller, arrivee, de)
  choix.push({ pa: sans.pa, gg: 0, debut: sans.e, fin: null, a: null, b: null })
  const ouvertes = stations.filter((s) => s.prix < DISSUASIF)
  const monte = ouvertes.map((s) => meilleur(aller, s, de))
  const descend = ouvertes.map((s) => meilleur(retour, s, de))
  ouvertes.forEach((a, i) => ouvertes.forEach((b, j) => {
    const pa = monte[i].pa + PA_TGV + descend[j].pa
    if (i === j || pa >= sans.pa) return
    const gg = prixTgv(a, b)
    if (budget === null || gg <= budget) choix.push({ pa, gg, debut: monte[i].e, fin: descend[j].e, a, b })
  }))
  // Du plus rapide au moins cher ; une étape n'est gardée que si elle fait vraiment baisser le prix
  choix.sort((p, q) => p.pa - q.pa || p.gg - q.gg)
  const front = []
  for (const c of choix) if (!front.length || c.gg === 0 || c.gg <= front.at(-1).gg * 0.8) { front.push(c); if (c.gg === 0) break }
  const gardes = front.length > 6 ? [...front.slice(0, 5), front.at(-1)] : front

  const detaille = (c) => {
    const etapes = []
    let ici = depart
    const va = (but, quoi) => {
      if (ici.x === but.x && ici.y === but.y && ici.n === but.n) return true
      const m = marche(ici, but, t, de)
      if (m) etapes.push({ type: 'marche', de: ici, a: but, gg: 0, quoi, ...m })
      ici = but
      return !!m
    }
    const prend = (r) => {
      const ok = va(r.entree, 'portail')
      etapes.push({ type: 'portail', pa: PA_PORTAIL, gg: 0, de: r.entree, a: r.sortie })
      ici = r.sortie
      return ok
    }
    const avant = []
    for (let e = c.debut; e.via; e = e.suite) avant.unshift(e.via)
    let ok = avant.every(prend)
    if (c.a) {
      ok = ok && va(c.a, 'tgv')
      etapes.push({ type: 'tgv', pa: PA_TGV, gg: c.gg, de: c.a, a: c.b })
      ici = c.b
      for (let e = c.fin; e.via; e = e.suite) ok = ok && prend(e.via)
    }
    ok = ok && va(arrivee, 'arrivee')
    return ok && { pa: etapes.reduce((s, e) => s + e.pa, 0), gg: c.gg, etapes }
  }
  return gardes.map(detaille).filter(Boolean).sort((p, q) => p.pa - q.pa || p.gg - q.gg).filter((c, i, l) => !i || c.gg < l[i - 1].gg)
}
