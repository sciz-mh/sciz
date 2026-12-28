// Préférences locales (navigateur) : thème et dernière coterie consultée.
import { reactive, watch } from 'vue'

export function read (key, fallback) {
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
  if (raw === 'light' || raw === 'dark' || raw === 'mh') return raw
  if (raw === '"light"' || raw === '"dark"') return JSON.parse(raw)
  return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light' // aucun choix enregistré : celui du navigateur
}

// Rythmes d'actualisation automatique proposés (Volière)
export const REFRESH_OPTIONS = [
  { sec: 0, label: 'Désactivée' },
  { sec: 30, label: 'Toutes les 30 secondes' },
  { sec: 60, label: 'Toutes les minutes' },
  { sec: 120, label: 'Toutes les 2 minutes' },
  { sec: 300, label: 'Toutes les 5 minutes' },
]

export const prefs = reactive({
  mode: readMode(), // 'light' | 'dark' | 'mh'
  coterieId: read('coterieID', -1),
  eventFilters: read('sciz.eventFilters', []),
  menuReplie: read('sciz.menuReplie', false), // menu latéral réduit aux icônes (ordinateur)
  compact: read('sciz.compact', false),
  refreshSec: read('sciz.refreshSec', 60), // actualisation automatique de la Volière (0 : désactivée)
})

watch(() => prefs.mode, (v) => localStorage.setItem('mode', v))
watch(() => prefs.coterieId, (v) => localStorage.setItem('coterieID', JSON.stringify(v)))
watch(() => prefs.menuReplie, (v) => localStorage.setItem('sciz.menuReplie', JSON.stringify(v)))
watch(() => prefs.eventFilters, (v) => localStorage.setItem('sciz.eventFilters', JSON.stringify(v)), { deep: true })
watch(() => prefs.compact, (v) => localStorage.setItem('sciz.compact', JSON.stringify(v)))
watch(() => prefs.refreshSec, (v) => localStorage.setItem('sciz.refreshSec', JSON.stringify(v)))
