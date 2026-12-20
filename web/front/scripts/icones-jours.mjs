// Rend les icônes des jours particuliers en PNG transparents, depuis le JSON de icones-jours.py :
// le site (480x400, le logo à sa place habituelle, 60 px de marge en haut) et Discord (128x128, centré).
import { readFileSync } from 'node:fs'
import { chromium } from 'playwright-core'

const icones = JSON.parse(readFileSync(process.argv[2], 'utf8'))
const logo = 'data:image/png;base64,' + readFileSync(new URL('../src/assets/images/logo.png', import.meta.url)).toString('base64')
const SORTIES = [
  { dossier: '../src/assets/images/', vb: '0 -60 480 400', w: 480, h: 400 },
  { dossier: '../../../bots/discord/icones/', vb: '0 -100 480 480', w: 128, h: 128 },
]
const b = await chromium.launch({ executablePath: process.env.CHROMIUM || '/usr/bin/chromium' })
const p = await b.newPage()
for (const [nom, [fond, dessus]] of Object.entries(icones)) {
  for (const s of SORTIES) {
    await p.setContent(`<body style="margin:0"><svg xmlns="http://www.w3.org/2000/svg" width="${s.w}" height="${s.h}" viewBox="${s.vb}" style="display:block">${fond}<image href="${logo}" x="0" y="0" width="480" height="288"/>${dessus}</svg>`)
    await p.locator('svg').screenshot({ path: new URL(s.dossier + 'jour-' + nom + '.png', import.meta.url).pathname, omitBackground: true })
  }
}
await b.close()
console.log(Object.keys(icones).length + ' icônes rendues')
