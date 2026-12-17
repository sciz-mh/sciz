// Préférences locales (navigateur) : thème et dernière coterie consultée.
import { reactive, watch } from 'vue'

function read (key, fallback) {
  try {
    const v = localStorage.getItem(key)
    return v === null ? fallback : JSON.parse(v)
  } catch {
    return fallback
  }
}

// Compatibilité avec l'ancienne interface : 'mode' valait 'light' ou 'dark' (chaîne brute)
function readMode () {
  const raw = localStorage.getItem('mode')
  if (raw === 'light' || raw === 'dark' || raw === 'system') return raw
  if (raw === '"light"' || raw === '"dark"' || raw === '"system"') return JSON.parse(raw)
  return 'system'
}

// Rythmes d'actualisation automatique proposés (Volière, administration)
export const REFRESH_OPTIONS = [
  { sec: 0, label: 'Désactivée' },
  { sec: 30, label: 'Toutes les 30 secondes' },
  { sec: 60, label: 'Toutes les minutes' },
  { sec: 120, label: 'Toutes les 2 minutes' },
  { sec: 300, label: 'Toutes les 5 minutes' },
]

export const prefs = reactive({
  mode: readMode(), // 'system' | 'light' | 'dark'
  coterieId: read('coterieID', -1),
  eventFilters: read('sciz.eventFilters', []),
  compact: read('sciz.compact', false),
  carteCategories: read('sciz.carteCategories', null), // null : celles affichées par défaut
  trajet: { de: true, portails: true, tgv: true, ...read('sciz.trajet', {}) }, // options de calcul de trajet sur la carte
  refreshSec: read('sciz.refreshSec', 60), // actualisation automatique de la Volière (0 : désactivée)
})

watch(() => prefs.mode, (v) => localStorage.setItem('mode', v))
watch(() => prefs.coterieId, (v) => localStorage.setItem('coterieID', JSON.stringify(v)))
watch(() => prefs.carteCategories, (v) => localStorage.setItem('sciz.carteCategories', JSON.stringify(v)))
watch(() => prefs.trajet, (v) => localStorage.setItem('sciz.trajet', JSON.stringify(v)), { deep: true })
watch(() => prefs.eventFilters, (v) => localStorage.setItem('sciz.eventFilters', JSON.stringify(v)), { deep: true })
watch(() => prefs.compact, (v) => localStorage.setItem('sciz.compact', JSON.stringify(v)))
watch(() => prefs.refreshSec, (v) => localStorage.setItem('sciz.refreshSec', JSON.stringify(v)))
