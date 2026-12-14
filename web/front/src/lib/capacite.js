// Capacités spéciales des monstres.
// SCIZ les écrit « Nom ; Carac1 | Carac2 ; 2T ; Portée », la durée et la portée
// étant facultatives (« Aura de Feu ; PV ; De zone »).

const clean = (s) => (s == null ? '' : String(s)).trim()

function duree (tours) {
  const n = parseInt(tours, 10)
  if (!Number.isFinite(n)) return null
  return n + (n > 1 ? ' tours' : ' tour')
}

function effets (s) {
  return clean(s).split('|').map(clean).filter(Boolean)
}

function result (nom, eff, dur, portee) {
  nom = clean(nom)
  if (!nom && !eff.length) return null
  return { nom, effets: eff, duree: dur, portee: clean(portee) || null }
}

// Depuis le texte d'une fiche (bestiaire, notification)
export function parseCapacite (text) {
  const parts = clean(text).split(';').map(clean)
  if (!parts[0]) return null
  let dur = null
  let portee = null
  for (const p of parts.slice(2)) {
    const m = p.match(/^(\d+)\s*T$/i)
    if (m) dur = duree(m[1])
    else if (p) portee = p
  }
  return result(parts[0], effets(parts[1]), dur, portee)
}

// Depuis les champs d'un événement (capa_desc, capa_effet, capa_tour, capa_portee)
export function capaciteFromFields (desc, effet, tour, portee) {
  return result(desc, effets(effet), duree(tour), portee)
}

