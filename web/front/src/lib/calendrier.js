// Calendrier trõll (même calcul que modules/calendrier.py) : cycles de 378 jours depuis
// le Mundidey de la Saison du Hum du 1er cycle, le 26/08/2001 ; la Saison du Hum dure
// 14 jours, puis 13 mois de 28 jours, chacun ouvert par un Mundidey.
import { dayKey, nowWall } from './time.js'

const ORIGINE = Date.UTC(2001, 7, 26)
const JOUR = 86400000
export const MOIS = ['Saison du Hum', 'Phoenix', 'Mouche', 'Dindon', 'Goblin', 'Démon', 'Limace', 'Rat',
  'Hydre', 'Ver', 'Fungus', 'Vouivre', 'Gnu', 'Scarabée']
const DEBUTS = [0, ...MOIS.slice(1).map((_, i) => 14 + 28 * i)]
const FEMININS = ['Mouche', 'Limace', 'Vouivre']
const FIXES = { '03-01': 'sang', '03-19': 'silence', '06-21': 'obscurite', '09-22': 'jeun', '10-25': 'paquerette', '10-31': 'alouine', '12-21': 'folie', '12-25': 'noel' }

// w : minuit d'un jour en heure murale (ms « comme si UTC »)
const minuit = (w) => Math.floor(w / JOUR) * JOUR

export function dateMh (w) {
  const n = Math.round((minuit(w) - ORIGINE) / JOUR)
  const o = ((n % 378) + 378) % 378
  const m = DEBUTS.findLastIndex((d) => d <= o)
  return { cycle: Math.floor(n / 378) + 1, mois: m, jour: o - DEBUTS[m] + 1 }
}

export const deMois = (m) => m === 0 ? 'de la ' + MOIS[0] : (/^[AEIOUÉH]/.test(MOIS[m]) ? "de l'" : FEMININS.includes(MOIS[m]) ? 'de la ' : 'du ') + MOIS[m]

export function prochainMundidey (w) {
  const { cycle, mois, jour } = dateMh(w)
  if (jour === 1) return { w: minuit(w), mois, cycle, dans: 0 }
  const fin = mois === 0 ? 14 : 28
  const suivant = minuit(w) + (fin - jour + 1) * JOUR
  return { w: suivant, ...dateMh(suivant), dans: fin - jour + 1 }
}

export function paques (annee) {
  const a = annee % 19; const b = Math.floor(annee / 100); const c = annee % 100
  const d = Math.floor(b / 4); const e = b % 4; const g = Math.floor((8 * b + 13) / 25)
  const h = (19 * a + b - d - g + 15) % 30; const i = Math.floor(c / 4); const k = c % 4
  const l = (32 + 2 * e + 2 * i - h - k) % 7; const m = Math.floor((a + 11 * h + 22 * l) / 451)
  const x = h + l - 7 * m + 114
  return Date.UTC(annee, Math.floor(x / 31) - 1, (x % 31) + 1)
}

// Icône du jour (nom de fichier dans assets/images/jours), ou null : jour fixe, Pähäk, puis Mundidey, puis Sainte Malchance
export function iconeDuJour (w = nowWall()) {
  const key = dayKey(w)
  if (FIXES[key.slice(5)]) return FIXES[key.slice(5)]
  if (minuit(w) === paques(+key.slice(0, 4))) return 'pahak'
  const { mois, jour } = dateMh(w)
  if (jour === 1) return mois === 0 ? 'cycle' : 'mundidey'
  if (jour === 13 && mois > 0) return 'malchance'
  return null
}

// « 22 Limace, cycle 25 » ou « Mundidey du Rat, cycle 25 »
export function texteDateMh (w = nowWall()) {
  const { cycle, mois, jour } = dateMh(w)
  return (jour === 1 ? 'Mundidey ' + deMois(mois) : jour + ' ' + MOIS[mois]) + ', cycle ' + cycle
}

// Bulle de la date : « Prochain Mundidey : Mundidey du Rat, dimanche 27/12/2026, dans 7 jours »
const fmtJour = new Intl.DateTimeFormat('fr-FR', { timeZone: 'UTC', weekday: 'long', day: '2-digit', month: '2-digit', year: 'numeric' })
export function texteProchainMundidey (w = nowWall()) {
  const p = prochainMundidey(w)
  const nom = 'Mundidey ' + deMois(p.mois) + ', cycle ' + p.cycle
  return p.dans === 0 ? "Aujourd'hui : " + nom : 'Prochain Mundidey : ' + nom + ', ' + fmtJour.format(new Date(p.w)) + ', dans ' + p.dans + (p.dans > 1 ? ' jours' : ' jour')
}
