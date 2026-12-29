// Coteries de l'utilisateur, partagées entre la navigation, la Volière et la page Coteries.
import { reactive, ref } from 'vue'
import { getGroups, getNonLus } from './api'
import { read } from './prefs'

// Carte ouverte à tous : lieux et monstres, sans aucune donnée de coterie
export const COMMUNE = { id: -1, nom: 'Communautaire' }

export const groups = reactive({
  loaded: false,
  loading: false,
  error: null,
  perso: null,
  coteries: [],
  invitations: [],
  admin: false, // administrateur de SCIZ ; le serveur vérifie lui-même chaque appel
})

// Sélection réservée à l'administrateur, proposée comme une coterie dans la Volière et sur la carte
export const TOUTES = { id: 0, nom: 'Toutes les coteries' }

// Échos non lus, par coterie
export const nonLus = reactive({})
export const chargeNonLus = () => getNonLus().then((n) => Object.assign(nonLus, n))
// Coterie choisie sur la page Échos : la pastille distingue ses échos de ceux des autres
export const CLE_ECHOS = 'sciz.echosCoterie'
export const coterieEchos = ref(read(CLE_ECHOS, null))
export const nbEchos = (n) => n + (n > 1 ? ' échos non lus' : ' écho non lu')
/** Échos non lus de la coterie c, des autres, et le détail par coterie */
export function resumeEchos (c) {
  const l = groups.coteries.filter((x) => nonLus[x.id])
  return {
    ici: nonLus[c] || 0,
    ailleurs: l.reduce((n, x) => n + (x.id === c ? 0 : nonLus[x.id]), 0),
    detail: l.map((x) => x.nom + ' : ' + nbEchos(nonLus[x.id])).join('\n'),
  }
}

let pending = null

export function loadGroups (force = false) {
  if (groups.loaded && !force) return Promise.resolve(groups)
  if (pending) return pending
  groups.loading = true
  pending = getGroups({ invites: true, hooks: true })
    .then((res) => {
      groups.perso = res.coterie_perso
      groups.coteries = res.coteries || []
      groups.invitations = res.invitations || []
      groups.admin = !!res.admin
      groups.loaded = true
      groups.error = null
      return groups
    })
    .catch((e) => {
      groups.error = e.message
      throw e
    })
    .finally(() => {
      groups.loading = false
      pending = null
    })
  return pending
}

export function resetGroups () {
  Object.assign(groups, { loaded: false, perso: null, coteries: [], invitations: [], admin: false, error: null })
}

export const allMemberCoteries = () => [...(groups.perso ? [groups.perso] : []), ...groups.coteries, ...(groups.admin ? [TOUTES] : [])]
