// Session utilisateur : le serveur dépose le JWT dans le cookie `sciz_session`
// au retour de l'authentification MountyHall (et lors d'un changement de troll de la maisonnée).
import { reactive } from 'vue'

const COOKIE = 'sciz_session'

export const session = reactive({
  jwt: '',
  user: null, // { id, nom, blason_uri, impersonatedBy }
  exp: 0, // ms epoch
})

// Aperçu d'une fiche dans le jeu, ouvert par l'extension (public/sciz.js) : jeton de lecture après le #, gardé en mémoire
const recu = new URLSearchParams(window.parent !== window ? location.hash.slice(1) : '')
const jetonApercu = recu.get('j') || ''
export const apercu = !!jetonApercu
// Réglages de la carte intégrée : gardés par l'extension, car le navigateur peut interdire tout stockage à un site dans un autre
export const reglagesApercu = (() => { try { return JSON.parse(recu.get('r')) || {} } catch { return {} } })()
export const zonesApercu = recu.get('z')
export const brouillonApercu = (() => { try { return JSON.parse(recu.get('e')) } catch { return null } })() // écho en cours d'écriture
if (apercu) history.replaceState(null, '', location.pathname + location.search)

let expiryTimer = null

function readCookie (name) {
  const prefix = name + '='
  for (const part of document.cookie.split(';')) {
    const c = part.trim()
    if (c.startsWith(prefix)) return decodeURIComponent(c.slice(prefix.length))
  }
  return ''
}

// Décodage base64url -> UTF-8 (les noms de trõlls ont des accents)
export function decodeJwtPayload (jwt) {
  const part = jwt.split('.')[1]
  if (!part) return null
  const b64 = part.replace(/-/g, '+').replace(/_/g, '/').padEnd(Math.ceil(part.length / 4) * 4, '=')
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))
  return JSON.parse(new TextDecoder().decode(bytes))
}

export function loadSession () {
  const jwt = jetonApercu || readCookie(COOKIE)
  if (!jwt || jwt.split('.').length < 3) return clearSession(false)
  let data
  try {
    data = decodeJwtPayload(jwt)
  } catch {
    return clearSession()
  }
  const exp = (data.exp || 0) * 1000
  if (!exp || exp <= Date.now() || data.hook_type === 'HOOK') return clearSession()
  session.jwt = jwt
  session.exp = exp
  session.user = { id: data.identity, nom: data.nom || '', blason_uri: data.blason_uri || null, impersonatedBy: data.impersonated_by || null }
  clearTimeout(expiryTimer)
  // setTimeout est limité à ~24,8 jours ; une session SCIZ dure au plus 24 h
  expiryTimer = setTimeout(() => {
    clearSession()
    onExpire()
  }, Math.min(exp - Date.now(), 2 ** 31 - 1))
  return true
}

export function clearSession (removeCookie = true) {
  clearTimeout(expiryTimer)
  session.jwt = ''
  session.user = null
  session.exp = 0
  if (removeCookie) document.cookie = COOKIE + '=; Max-Age=0; path=/; secure; samesite=lax'
  return false
}

export const isAuthenticated = () => !!session.jwt && session.exp > Date.now()

let onExpire = () => {}
export function setExpireHandler (fn) { onExpire = fn }
