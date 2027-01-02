// Accès à l'API Flask de SCIZ (mêmes routes et mêmes contrats que l'ancienne interface).
import { session } from './session'

export const API_URL = '/api'

export class ApiError extends Error {
  constructor (message, status, data) {
    super(message)
    this.status = status
    this.data = data
  }
}

// Appelé quand le serveur refuse la session (jeton expiré ou révoqué)
let onUnauthorized = () => {}
export function setUnauthorizedHandler (fn) { onUnauthorized = fn }

async function request (method, path, body) {
  const headers = { Accept: 'application/json' }
  if (session.jwt) headers.Authorization = session.jwt
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  let res
  try {
    res = await fetch(API_URL + path, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      credentials: 'same-origin',
    })
  } catch (e) {
    throw new ApiError('Le serveur SCIZ est injoignable. Vérifiez votre connexion.', 0)
  }
  let data = null
  const text = await res.text()
  if (text) {
    try { data = JSON.parse(text) } catch { data = text }
  }
  if (!res.ok) {
    // Les refus de flask-jwt-extended (jeton expiré, invalide) répondent { msg } en 401/422 ;
    // les refus métier de SCIZ répondent { message: 'Autorisation requise' } et ne déconnectent pas.
    const jwtRefused = (res.status === 401 || res.status === 422) && data && typeof data === 'object' && 'msg' in data
    if (jwtRefused && session.jwt) {
      onUnauthorized()
      throw new ApiError('Votre session a expiré, reconnectez-vous.', res.status, data)
    }
    const msg = (data && typeof data === 'object' && data.message) || defaultMessage(res.status)
    throw new ApiError(msg, res.status, data)
  }
  return data
}

function defaultMessage (status) {
  if (status === 401) return 'Session expirée, reconnectez-vous.'
  if (status === 403) return 'Accès refusé.'
  if (status === 404) return 'Ressource introuvable.'
  if (status >= 500) return 'Erreur du serveur SCIZ, réessayez plus tard.'
  return 'Une erreur est survenue.'
}

const get = (p) => request('GET', p)
const post = (p, b = {}) => request('POST', p, b)
const del = (p, b) => request('DELETE', p, b)

// MONSTRES / BESTIAIRE
export const searchMobs = (search) => post('/mobs', { search })
export const getCdmCount = () => get('/nbCDM')
export const getBestiaire = (name, age) => post('/bestiaire', { name, age })

// PROFIL
export const getProfil = () => get('/profil')
export const saveProfil = (data) => post('/profil', data)
export const deleteProfil = () => del('/profil')
export const getMhCalls = (page) => get('/calls/' + page)
export const doMhCall = (script) => post('/mh_sp_call/' + script)

// MAISONNÉE
export const getMaisonnee = () => get('/maisonnee')
export const loginAs = (id) => post('/login_as/' + id)
export const getAdminUsers = (q) => get('/admin/users?' + new URLSearchParams({ q }))
export const impersonate = (id) => post('/admin/impersonate/' + id)
export const stopImpersonation = () => post('/impersonate/stop')

// COTERIES
export function getGroups ({ invites = false, hooks = false } = {}) {
  let url = '/groups'
  if (invites) url += '/withinvites'
  if (hooks) url += '/withhooks'
  return get(url)
}
export const setGroup = (id, data) => post('/group/' + id, data)
export const createGroup = (data) => post('/group/create', data)
export const deleteGroup = (id) => del('/group/' + id)
export const getPartages = (id) => get('/shares/' + id)
export const appelMembre = (coterieId, userId, script, force) => post(`/shares/${coterieId}/appel/${userId}/${script}`, { force })
export const deleteOwnShare = (id) => del('/shares/' + id)
export const acceptInvite = (id, partage) => post('/share/invite/' + id, partage)
export const declineInvite = (id) => del('/share/invite/' + id)
export const getInvitableUsers = (coterieId) => get('/users/' + coterieId)

// HOOKS
export const renewHook = (id) => post('/hook/renew/' + id)

// NOTIFICATIONS DESKTOP
export const etatDesktop = (endpoint) => post('/desktop/etat', { endpoint })
export const reglerDesktop = (reglage) => post('/desktop', reglage)
export const testerDesktop = (endpoint) => post('/desktop/test', { endpoint })
export const oublierDesktop = (endpoint) => post('/desktop/oublier', { endpoint })

// ÉVÉNEMENTS
// lastTime : horodatage (ms epoch) ; revert = événements antérieurs à lastTime, sinon postérieurs
export function getEvents (coterieId, { limit = 30, offset = 0, lastTime = 0, revert = false, types = [], numero = '', coterie = null } = {}) {
  let url = `/events/${coterieId}/${limit}/${offset}/${Math.max(0, Math.round(lastTime))}`
  if (revert) url += '/revert'
  const q = new URLSearchParams()
  if (types && types.length) q.set('types', types.join(','))
  if (numero) q.set('numero', numero)
  if (coterie) q.set('coterie', coterie) // administrateur : une seule parmi toutes
  return get(url + (q.size ? '?' + q : ''))
}
export const deleteEvent = (id) => del('/events/' + id)

// CARTE
// id -1 : la carte communautaire
const carteDe = (id) => '/carte/' + (id < 0 ? 'communautaire' : id)
export const getCarte = (coterieId, jours, pres = {}) => get(`${carteDe(coterieId)}?${new URLSearchParams({ jours, ...pres })}`)
export const getCarteLieux = () => get('/carte/lieux')
export const getCarteStations = () => get('/carte/stations')
export const getCarteFiche = (coterieId, genre, id) => get(`${carteDe(coterieId)}/${genre}/${id}`)
export const saveDiplomatie = (coterieId, ligne) => post('/diplomatie/' + coterieId, ligne)
export const deleteDiplomatie = (coterieId, id) => del(`/diplomatie/${coterieId}/${id}`)
export const lotDiplomatie = (coterieId, lot) => post(`/diplomatie/${coterieId}/lot`, lot) // { ids, statut } ou { ids, retire: true }
export const searchDiplomatie = (genre, q, coterie) => get('/diplomatie/cherche?' + new URLSearchParams({ genre, q, coterie }))
export const saveStatuts = (coterieId, statuts) => post(`/diplomatie/${coterieId}/statuts`, statuts) // [{ cle?, label, couleur }]

// ÉCHOS : chaque appel rend la page à jour, sauf « lu » ({ non_lus })
export const getNonLus = () => get('/echos')
export const getEchos = (cid) => get('/echos/' + cid)
export const saveEcho = (cid, echo) => post('/echos/' + cid, echo)
export const deleteEcho = (cid, id) => del(`/echos/${cid}/${id}`)
export const ordreEchos = (cid, ids) => post(`/echos/${cid}/ordre`, ids)
export const luEchos = (cid, ids) => post(`/echos/${cid}/lu`, ids)
export const getProies = (cid) => get(`/echos/${cid}/proies`) // { membres, groupes, echos }
export const lanceProies = (cid, chasse) => post(`/echos/${cid}/proies`, chasse) // { proies }
export const saveEchoGroupe = (cid, groupe) => post(`/echos/${cid}/groupes`, groupe)
export const deleteEchoGroupe = (cid, id) => del(`/echos/${cid}/groupes/${id}`)

// COMPTES DISCORD LIÉS
export const getDiscord = () => get('/discord')
export const deleteDiscord = (id) => del('/discord/' + id)
export const pingDiscord = (id, ping) => post('/discord/' + id, { ping })
export const codeDiscord = () => post('/discord/code')

// STATISTIQUES (sans période, le serveur prend le mois en cours)
const periodeQuery = ({ gran, debut, types = [] }) => new URLSearchParams([['gran', gran], ...(debut ? [['debut', debut]] : []), ...types.map((t) => ['type', t])])
export const getStats = (p) => get('/stats?' + periodeQuery(p))
export const getMesStats = (p) => get('/mes-stats?' + periodeQuery(p))
export const getStatsCoterie = (id, p) => get('/stats/coterie/' + id + '?' + periodeQuery(p))
export const getStatsTrolls = () => get('/stats/trolls')

// Administration (le serveur refuse tout autre trõll que le créateur)
export const searchTrollarium = (q) => get('/trollarium/cherche?' + new URLSearchParams({ q }))
export const getTrollarium = (coterieId, id) => get(`/trollarium/${coterieId}/${id}`)
export const getTrollariumEnnemis = (coterieId) => get(`/trollarium/${coterieId}/ennemis`)
export const getTrollariumRaccourcis = (coterieId) => get(`/trollarium/${coterieId}/raccourcis`)
export const getTrollariumMail = (coterieId, eventId) => get(`/trollarium/${coterieId}/mail/${eventId}`)
export const getAdminCoteries = () => get('/admin/coteries')
