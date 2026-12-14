// Les dates de l'API sont des heures de Paris « naïves », que Flask sérialise avec un faux suffixe GMT
// (ex. "Mon, 14 Dec 2026 10:16:10 GMT" = 10h16 heure de Paris).
// On les manipule donc comme des « heures murales » : Date.parse() puis affichage en UTC.
// Pour les envoyer au serveur (qui fait datetime.fromtimestamp en heure de Paris),
// on reconvertit en vrai epoch avec wallToEpoch().

const TZ = 'Europe/Paris'

export const wallMs = (s) => (s ? Date.parse(s) : NaN)

const parisParts = new Intl.DateTimeFormat('en-GB', {
  timeZone: TZ, hourCycle: 'h23',
  year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit',
})

// Heure murale de Paris (en ms « comme si UTC ») pour un instant donné
function parisWall (epoch) {
  const p = Object.fromEntries(parisParts.formatToParts(new Date(epoch)).map((x) => [x.type, x.value]))
  return Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute, +p.second)
}

export const nowWall = () => parisWall(Date.now())

export function wallToEpoch (wall) {
  let e = wall - (parisWall(wall) - wall)
  e = wall - (parisWall(e) - e)
  return e
}

const fmtTime = new Intl.DateTimeFormat('fr-FR', { timeZone: 'UTC', hour: '2-digit', minute: '2-digit', second: '2-digit' })
const fmtShortTime = new Intl.DateTimeFormat('fr-FR', { timeZone: 'UTC', hour: '2-digit', minute: '2-digit' })
const fmtDay = new Intl.DateTimeFormat('fr-FR', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'long' })
const fmtDayYear = new Intl.DateTimeFormat('fr-FR', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
const fmtDateTime = new Intl.DateTimeFormat('fr-FR', { timeZone: 'UTC', day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit' })

export const formatTime = (w) => fmtTime.format(new Date(w))
export const formatShortTime = (w) => fmtShortTime.format(new Date(w))
export const formatDateTime = (w) => fmtDateTime.format(new Date(w))
export const dayKey = (w) => new Date(w).toISOString().slice(0, 10)

export function dayLabel (w) {
  const key = dayKey(w)
  const now = nowWall()
  if (key === dayKey(now)) return "Aujourd'hui"
  if (key === dayKey(now - 86400000)) return 'Hier'
  const s = (new Date(w).getUTCFullYear() === new Date(now).getUTCFullYear() ? fmtDay : fmtDayYear).format(new Date(w))
  return s.charAt(0).toUpperCase() + s.slice(1)
}

// "il y a 5 min", "il y a 3 h"… pour les dates récentes
export function relative (w) {
  const diff = Math.round((nowWall() - w) / 1000)
  if (diff < 45) return "à l'instant"
  if (diff < 3600) return `il y a ${Math.round(diff / 60)} min`
  if (diff < 86400) return `il y a ${Math.round(diff / 3600)} h`
  return null
}
