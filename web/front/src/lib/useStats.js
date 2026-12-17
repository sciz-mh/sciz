// Chargement d'une page de statistiques à chaque changement de période ou de filtre
import { ref, watch } from 'vue'

export function useStats (fetcher, sources) {
  const data = ref(null)
  const loading = ref(false)
  const error = ref(null)
  let gen = 0
  watch(sources, async () => {
    const g = ++gen   // une réponse arrivée après un autre changement est ignorée
    loading.value = true
    error.value = null
    try {
      const res = await fetcher()
      if (g === gen) data.value = res
    } catch (e) {
      if (g === gen) error.value = e.message
    } finally {
      if (g === gen) loading.value = false
    }
  })   // premier chargement : le sélecteur de période donne sa valeur en s'affichant
  return { data, loading, error }
}
