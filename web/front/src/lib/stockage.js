// À importer en premier. Dans l'aperçu ouvert depuis le jeu, un navigateur qui bloque les données des sites tiers
// refuse jusqu'à la lecture de localStorage : on le remplace par une mémoire qui dure le temps de la page.
try { window.localStorage.getItem('') } catch {
  const m = new Map()
  Object.defineProperty(window, 'localStorage', { value: { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => { m.set(k, String(v)) }, removeItem: (k) => { m.delete(k) } } })
}
