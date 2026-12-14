// Captures d'écran de contrôle (développement) : node scripts/shoot.mjs <dossier> [scénario...]
// Nécessite le serveur `npm run dev:mock` sur le port 5173.
import { chromium } from 'playwright-core'
import { mkdirSync } from 'node:fs'

const out = process.argv[2] || './shots'
const only = process.argv.slice(3)
mkdirSync(out, { recursive: true })
const BASE = process.env.BASE || 'http://localhost:5173'

const VIEWPORTS = { desktop: { width: 1440, height: 900 }, mobile: { width: 390, height: 844 } }

const SCENARIOS = {
  landing: { path: '/', auth: false },
  voliere: { path: '/voliere', wait: '.event-row' },
  'voliere-open': { path: '/voliere', wait: '.event-row', act: async (p) => { await p.locator('.event-row .row-main').nth(1).click(); await p.waitForTimeout(400) } },
  bestiaire: { path: '/bestiaire' },
  coteries: { path: '/coteries', wait: '.v-list-item' },
  'coterie-membres': { path: '/coteries/2', wait: '.coterie-detail', act: async (p) => { await p.getByRole('tab', { name: /Membres/ }).click(); await p.waitForTimeout(500) } },
  'coterie-integrations': { path: '/coteries/2', wait: '.coterie-detail', act: async (p) => { await p.getByRole('tab', { name: /Intégrations/ }).click(); await p.waitForTimeout(500) } },
  invitation: { path: '/coteries/4', wait: '.coterie-detail' },
  'bestiaire-result': { path: '/bestiaire', act: async (p) => { await p.locator('.search input').fill('gobelin'); await p.waitForTimeout(900); await p.locator('.v-overlay .v-list-item').first().click(); await p.waitForTimeout(900) } },
  format: { path: '/coteries/2', wait: '.coterie-detail', act: async (p) => { await p.getByRole('tab', { name: /Intégrations/ }).click(); await p.getByRole('button', { name: 'Options Discord' }).click(); await p.getByText('Format des notifications…').click(); await p.waitForTimeout(600); const combat = p.locator('.v-list-item', { hasText: 'Combats' }); if (await combat.count()) await combat.first().click(); else { await p.getByLabel('Section').click({ force: true }); await p.waitForTimeout(400); await p.getByRole('option', { name: 'Combats' }).click() } await p.waitForTimeout(500) } },
  profil: { path: '/profil', wait: '.profil' },
  notfound: { path: '/nimporte-quoi', auth: false },
}

const browser = await chromium.launch({ executablePath: process.env.CHROMIUM || '/usr/bin/chromium', args: ['--no-sandbox'] })
const errors = []
for (const [name, sc] of Object.entries(SCENARIOS)) {
  if (only.length && !only.includes(name)) continue
  for (const [vp, size] of Object.entries(VIEWPORTS)) {
    for (const scheme of sc.schemes || ['light', 'dark']) {
      const ctx = await browser.newContext({ viewport: size, colorScheme: scheme, deviceScaleFactor: vp === 'mobile' ? 2 : 1, locale: 'fr-FR', timezoneId: 'Europe/Paris' })
      const page = await ctx.newPage()
      page.on('pageerror', (e) => errors.push(`[${name}/${vp}/${scheme}] ${e.message}`))
      page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errors.push(`[${name}/${vp}/${scheme}] console.${m.type()}: ${m.text()}`) })
      if (sc.auth !== false) await page.goto(BASE + '/api/login')
      await page.goto(BASE + sc.path)
      try { if (sc.wait) await page.waitForSelector(sc.wait, { timeout: 8000 }) } catch { errors.push(`[${name}/${vp}/${scheme}] sélecteur ${sc.wait} absent`) }
      await page.waitForTimeout(700)
      if (sc.act) await sc.act(page)
      await page.screenshot({ path: `${out}/${name}-${vp}-${scheme}.png`, fullPage: sc.full === true })
      await ctx.close()
    }
  }
}
await browser.close()
console.log(errors.length ? [...new Set(errors)].join('\n') : 'Aucune erreur de console.')
