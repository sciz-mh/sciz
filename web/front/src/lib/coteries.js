// Coteries de l'utilisateur, partagées entre la navigation, la Volière et la page Coteries.
import { reactive } from 'vue'
import { getGroups } from './api'

export const groups = reactive({
  loaded: false,
  loading: false,
  error: null,
  perso: null,
  coteries: [],
  invitations: [],
})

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
  Object.assign(groups, { loaded: false, perso: null, coteries: [], invitations: [], error: null })
}

export const allMemberCoteries = () => (groups.perso ? [groups.perso, ...groups.coteries] : [...groups.coteries])
export const findCoterie = (id) => [groups.perso, ...groups.coteries, ...groups.invitations].find((c) => c && c.id === id) || null
