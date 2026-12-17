// Capacités spéciales des monstres.
// SCIZ les écrit « Nom ; Carac1 | Carac2 ; 2T ; Portée », la durée et la portée
// étant facultatives (« Aura de Feu ; PV ; De zone »).

const clean = (s) => (s == null ? '' : String(s)).trim()

function duree (tours) {
  const n = parseInt(tours, 10)
  if (!Number.isFinite(n)) return null
  return n + (n > 1 ? ' tours' : ' tour')
}

// Bonus en % de dés : « DEG : +2 | Dé Deg : +20 % » → « DEG : +2 +20%D3 »
const des = (s) => s
  .replace(/Dé (Att|Esq|Deg) : ([-+][\d\\+-]+) ?%/gi, (_, c, v) => `${c.toUpperCase()} : ${v}%D${/deg/i.test(c) ? 3 : 6}`)
  .replace(/(ATT|ESQ|DEG)( : [-+][\d\\+-]+) \| \1 : (?=[-+][\d\\+-]+%D)/g, '$1$2 ')

function effets (s) {
  return des(clean(s)).split('|').map(clean).filter(Boolean)
}

function result (nom, eff, dur, portee) {
  nom = clean(nom)
  if (!nom && !eff.length) return null
  return { nom, effets: eff, duree: dur, portee: clean(portee) || null }
}

// Depuis le texte d'une fiche (bestiaire, notification). Deux formats :
//   « Spores ; Esquive | Vue ; 2T ; De zone »            (ancien)
//   « Spores : ESQ, VUE/2T (de zone) »                   (actuel)
export function parseCapacite (text) {
  text = clean(text)
  if (!text) return null
  if (text.includes(';')) {
    const parts = text.split(';').map(clean)
    let dur = null
    let portee = null
    for (const p of parts.slice(2)) {
      const m = p.match(/^(\d+)\s*T$/i)
      if (m) dur = duree(m[1])
      else if (p) portee = p
    }
    return result(parts[0], effets(parts[1]), dur, portee)
  }
  const [, debut, tours, fin] = text.match(/^(.*?)(?:\/(\d+)T)?(?:\s+\(([^()]+)\))?$/)
  const [head, ...rest] = [debut, tours && tours + ' tours', fin].filter(Boolean).map(clean)
  const i = head.indexOf(' : ')
  const nom = i >= 0 ? head.slice(0, i) : head
  const eff = i >= 0 ? head.slice(i + 3).split(',').map(clean).filter(Boolean) : []
  let dur = null
  let portee = null
  for (const p of rest) {
    const m = p.match(/^(\d+)\s*tours?$/i)
    if (m) dur = duree(m[1])
    else if (p) portee = p.charAt(0).toUpperCase() + p.slice(1)
  }
  return result(nom, eff, dur, portee)
}

// Depuis les champs d'un événement (capa_desc, capa_effet, capa_tour, capa_portee)
export function capaciteFromFields (desc, effet, tour, portee) {
  return result(desc, effets(effet), duree(tour), portee)
}

