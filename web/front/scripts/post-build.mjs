// Range la sortie de build comme Flask l'attend :
//   dist-public/template/index.html  (template_folder)
//   dist-public/static/...           (static_folder, servi sous /static)
import { mkdirSync, renameSync, existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'dist-public')
const from = join(root, 'static', 'index.html')
const toDir = join(root, 'template')
if (!existsSync(from)) {
  console.error('index.html introuvable dans', from)
  process.exit(1)
}
mkdirSync(toDir, { recursive: true })
renameSync(from, join(toDir, 'index.html'))
console.log('index.html -> dist-public/template/index.html')
