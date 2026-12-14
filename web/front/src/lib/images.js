// Images de l'application, par nom de fichier (avec ou sans extension) :
// l'API renvoie par exemple icon: "monster-map-icon.svg".
const files = import.meta.glob('../assets/images/*.{png,svg,gif,jpg}', { eager: true, import: 'default', query: '?url' })

const byName = {}
for (const [path, url] of Object.entries(files)) {
  const file = path.split('/').pop()
  byName[file] = url
  byName[file.replace(/\.[^.]+$/, '')] = url
}

export function image (name) {
  if (!name) return byName['sciz-logo-quarter']
  return byName[name] || byName[name.replace(/\.[^.]+$/, '')] || byName['sciz-logo-quarter']
}
