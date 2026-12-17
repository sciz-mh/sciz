// Périodes et nombres des pages « Stats » et « Mes stats »
export const GRANS = [
  { value: 'jour', label: 'Jour', par: 'par jour', sur: (n) => `${n} derniers jours` },
  { value: 'semaine', label: 'Semaine', par: 'par semaine', sur: (n) => `${n} dernières semaines complètes` },
  { value: 'mois', label: 'Mois', par: 'par mois', sur: (n) => `${n} derniers mois complets` },
  { value: 'annee', label: 'Année', par: 'par an', sur: (n) => `${n} dernières années complètes` },
  { value: 'tout', label: '∞', titre: 'Depuis le début' },
]
export const granOf = (g) => GRANS.find((x) => x.value === g)
export const fmt = (n) => (n ?? 0).toLocaleString('fr-FR')
// Moyenne : une décimale sous 10, sinon « 0 décès par jour »
export const fmtMoy = (n) => n.toLocaleString('fr-FR', { maximumFractionDigits: n < 10 ? 1 : 0 })
export const pct = (a, b) => (b ? Math.round((100 * a) / b) : null)
export const rang = (n) => n.toLocaleString('fr-FR') + (n === 1 ? 'er' : 'e')

const pad = (n) => String(n).padStart(2, '0')
export const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
const day = (s) => new Date(s.length === 10 ? s + 'T00:00:00' : s)
const JOUR = { day: 'numeric', month: 'short', year: 'numeric' }
export const jourLong = (s) => day(s).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' }).replace(/^1 /, '1er ')

export function range (a, b) {
  const A = day(a); const B = new Date(day(b) - 1)
  const heure = day(b).getHours() || day(b).getMinutes()
  const fin = heure ? day(b).toLocaleString('fr-FR', { ...JOUR, hour: '2-digit', minute: '2-digit' }) : B.toLocaleDateString('fr-FR', JOUR)
  if (iso(A) === iso(B)) return `le ${A.toLocaleDateString('fr-FR', JOUR)}` + (heure ? ` jusqu'à ${day(b).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}` : '')
  return `du ${A.toLocaleDateString('fr-FR', JOUR)} au ${fin}`
}

// Points de la courbe des événements : libellé court sous la barre, complet au survol
export function points (courbe, gran) {
  if (gran === 'tout') gran = 'annee'
  return courbe.map(({ debut, n }) => {
    const d = day(debut)
    const court = gran === 'annee' ? String(d.getFullYear()) : gran === 'mois' ? d.toLocaleDateString('fr-FR', { month: 'short' }) : d.toLocaleDateString('fr-FR', { day: 'numeric', month: 'numeric' })
    const long = gran === 'annee' ? court : gran === 'mois' ? d.toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' }) : (gran === 'semaine' ? 'Semaine du ' : '') + jourLong(debut)
    return { debut, n, court, long }
  })
}
export const pointsHeures = (heures) => heures.map((n, h) => ({ n, court: h % 3 ? '' : h + 'h', long: `de ${h}h à ${h + 1}h` }))
