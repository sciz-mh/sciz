// Parcours de bout en bout sur la fausse API (npm run dev:mock doit tourner) : node scripts/e2e.mjs
import { chromium } from 'playwright-core'

const BASE = process.env.BASE || 'http://localhost:5173'
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM || '/usr/bin/chromium', args: ['--no-sandbox'] })
const results = []
const pageErrors = []

async function step (name, fn) {
  try {
    await fn()
    results.push(['OK ', name])
  } catch (e) {
    results.push(['KO ', name + ' — ' + e.message.split('\n')[0]])
  }
}
const expect = (cond, msg) => { if (!cond) throw new Error(msg) }

async function newPage (viewport = { width: 1440, height: 900 }) {
  const ctx = await browser.newContext({ viewport, locale: 'fr-FR', timezoneId: 'Europe/Paris' })
  const page = await ctx.newPage()
  page.on('pageerror', (e) => pageErrors.push(e.message))
  page.on('dialog', (d) => d.accept())
  return page
}
const toast = async (page, text) => {
  await page.locator('.v-snackbar', { hasText: text }).first().waitFor({ timeout: 5000 })
}

const page = await newPage()

await step('Garde : /voliere sans session renvoie vers l\'accueil', async () => {
  await page.goto(BASE + '/voliere')
  await page.waitForURL(/\/\?next=%2Fvoliere|\/\?next=\/voliere/)
  await page.getByText('Se connecter avec MountyHall').waitFor()
})

await step('Ancienne adresse /event redirigée (après connexion)', async () => {
  await page.goto(BASE + '/api/login')
  await page.goto(BASE + '/event')
  await page.waitForURL(/\/voliere$/)
})

await step('Invitations en attente proposées à la connexion, « Plus tard »', async () => {
  const dlg = page.locator('.invites')
  await dlg.waitFor()
  await dlg.getByText('La Horde Joyeuse').waitFor()
  await page.keyboard.press('Escape')
  await page.waitForTimeout(300)
  expect(await dlg.isVisible(), 'la fenêtre se ferme avec Échap')
  await dlg.getByText('Plus tard').click()
  await dlg.waitFor({ state: 'hidden' })
  await page.reload()
  await page.locator('.event-row').first().waitFor()
  await page.waitForTimeout(500)
  expect(!(await dlg.isVisible()), 'la fenêtre revient malgré « Plus tard »')
})

await step('Volière : chargement et regroupement par jour', async () => {
  await page.locator('.event-row').first().waitFor()
  expect(await page.locator('.day-header').count() >= 1, 'aucun en-tête de jour')
  expect(await page.locator('.event-row').count() >= 20, 'moins de 20 événements')
})

await step('Volière : défilement infini', async () => {
  const before = await page.locator('.event-row').count()
  for (let i = 0; i < 4; i++) { await page.mouse.wheel(0, 20000); await page.waitForTimeout(700) }
  const after = await page.locator('.event-row').count()
  expect(after > before, `pas de chargement supplémentaire (${before} -> ${after})`)
})

await step('Volière : filtre par type (CdM uniquement)', async () => {
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.locator('.filters .v-chip', { hasText: 'CdM' }).click()
  await page.waitForTimeout(800) // le filtre recharge la liste depuis le serveur
  await page.locator('.event-row').first().waitFor()
  const types = await page.locator('.event-row .meta-type').allTextContents()
  expect(types.length > 0 && types.every((t) => t.trim() === 'CdM'), 'des types autres que CdM : ' + [...new Set(types)].join(','))
  await page.locator('.filters .v-chip', { hasText: 'CdM' }).click()
  await page.waitForTimeout(800)
  await page.locator('.event-row').first().waitFor()
})

await step('Volière : recherche plein texte', async () => {
  await page.getByPlaceholder('Rechercher').fill('gowap')
  await page.waitForTimeout(300)
  const rows = await page.locator('.event-row .row-summary').allTextContents()
  expect(rows.length > 0 && rows.every((r) => r.toLowerCase().includes('gowap')), 'résultat non filtré')
  await page.getByPlaceholder('Rechercher').fill('')
})

await step('Volière : détail d\'un événement et mail d\'origine', async () => {
  await page.locator('.event-row .row-main').first().click()
  await page.locator('.row-details .raw-text').first().waitFor()
  await page.locator('.event-row').first().hover()
  await page.locator('.event-row').first().getByRole('button', { name: "Mail d'origine" }).click()
  await page.getByText('Mail d\'exemple généré').waitFor()
  await page.keyboard.press('Escape')
})

await step('Volière : suppression d\'un événement personnel', async () => {
  const first = page.locator('.event-row').first()
  const summary = await first.locator('.row-summary').textContent()
  await first.hover()
  await first.getByRole('button', { name: 'Supprimer', exact: true }).click()
  await page.getByRole('button', { name: 'Supprimer', exact: true }).last().click()
  await toast(page, 'supprimé')
  const firstNow = await page.locator('.event-row .row-summary').first().textContent()
  expect(firstNow !== summary, 'événement toujours affiché')
})

await step('Volière : remonter le temps (hier midi)', async () => {
  await page.getByRole('button', { name: 'Remonter le temps' }).click()
  const d = new Date(Date.now() - 86400000)
  const v = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T12:00`
  await page.locator('input[type="datetime-local"]').fill(v)
  await page.getByRole('button', { name: 'Afficher', exact: true }).click()
  await page.getByText('Notifications antérieures au').waitFor()
  await page.locator('.event-row').first().waitFor()
  const header = await page.locator('.day-header span').first().textContent()
  expect(header !== "Aujourd'hui", 'des événements d\'aujourd\'hui restent affichés')
  await page.getByRole('button', { name: 'Revenir au présent' }).first().click()
})

await step('Volière : changer de coterie', async () => {
  await page.locator('.coterie-select').click()
  await page.locator('.v-overlay .v-list-item', { hasText: 'Les Chasseurs du Nord' }).click()
  await page.waitForTimeout(800)
  const owners = new Set(await page.locator('.event-row .meta-owner').allTextContents())
  expect(owners.size > 1, 'un seul auteur dans une coterie de groupe')
})

await step('Coteries : description enregistrée automatiquement', async () => {
  await page.goto(BASE + '/coteries/2')
  await page.locator('.coterie-detail').waitFor()
  await page.getByLabel('Description').fill('Nouvelle description de test')
  await page.getByLabel('Nom', { exact: true }).click() // sortie du champ
  await toast(page, 'Coterie enregistrée')
  expect(await page.getByRole('button', { name: 'Enregistrer' }).count() === 0, 'il reste un bouton Enregistrer')
})

await step('Coteries : inviter un trõll dès la sélection, puis annuler', async () => {
  await page.getByRole('tab', { name: /Membres/ }).click()
  await page.getByLabel('Inviter des trõlls').click()
  await page.locator('.v-overlay .v-list-item', { hasText: 'Zorglùb' }).click()
  await toast(page, 'Invitation envoyée à Zorglùb')
  const chip = page.locator('.v-chip', { hasText: 'Zorglùb · en attente' })
  await chip.waitFor()
  await chip.getByRole('button', { name: /Annuler l'invitation/ }).click()
  await toast(page, 'Invitation de Zorglùb annulée')
  await chip.waitFor({ state: 'hidden' })
  // de nouveau invitable
  await page.getByLabel('Inviter des trõlls').click()
  await page.locator('.v-overlay .v-list-item', { hasText: 'Zorglùb' }).click()
  await toast(page, 'Invitation envoyée à Zorglùb')
  await chip.waitFor()
})

await step('Coteries : nommer un administrateur', async () => {
  await page.getByRole('button', { name: 'Gérer Krok Mâchefer' }).click()
  await page.getByText('Nommer administrateur').click()
  await toast(page, 'Krok Mâchefer est administrateur')
  const row = page.locator('.member', { hasText: 'Krok Mâchefer' })
  await row.getByText('Admin', { exact: true }).waitFor()
})

await step('Coteries : éditeur de format (ajout d\'un filtre)', async () => {
  await page.getByRole('tab', { name: /Intégrations/ }).click()
  await page.getByRole('button', { name: 'Options Discord' }).click()
  await page.getByText('Format des notifications…').click()
  await page.getByPlaceholder('Nouveau filtre…').fill('Gowap')
  await page.getByRole('button', { name: 'Ajouter le filtre' }).click()
  await page.getByRole('button', { name: 'Enregistrer' }).last().click()
  await toast(page, 'Format sauvegardé')
  await page.locator('.v-list-item', { hasText: 'Combats' }).click()
  await page.getByText('Gabarit de la notification').waitFor()
  await page.getByRole('button', { name: 'Fermer' }).first().click()
})

await step('Coteries : accepter une invitation', async () => {
  await page.goto(BASE + '/coteries/4')
  await page.getByText('Vous êtes invité').waitFor()
  await page.getByRole('button', { name: "Accepter l'invitation" }).click()
  await toast(page, 'Invitation acceptée')
  await page.getByRole('tab', { name: 'Général' }).waitFor()
})

await step('Coteries : créer une coterie', async () => {
  await page.getByRole('button', { name: 'Nouvelle coterie' }).click()
  await page.getByLabel('Nom de la coterie').fill('Coterie de test')
  await page.getByRole('button', { name: 'Créer' }).click()
  await toast(page, 'Coterie créée')
  await page.locator('.detail-title', { hasText: 'Coterie de test' }).waitFor()
})

await step('Profil : courriel enregistré automatiquement', async () => {
  await page.goto(BASE + '/profil')
  await page.locator('.profil .v-slider').first().waitFor()
  await page.getByLabel('Votre courriel').fill('nouveau@example.org')
  await toast(page, 'Profil enregistré')
  await page.reload()
  await page.locator('.profil .v-slider').first().waitFor()
  expect(await page.getByLabel('Votre courriel').inputValue() === 'nouveau@example.org', 'courriel non conservé')
})

await step('Profil : rafraîchir la vue (appel MH)', async () => {
  await page.getByRole('button', { name: 'Rafraîchir ma vue' }).click()
  await toast(page, 'effectué')
})

await step('Bestiaire : recherche et fiche', async () => {
  await page.goto(BASE + '/bestiaire')
  await page.locator('.search input').fill('squel')
  await page.locator('.v-overlay .v-list-item', { hasText: 'Squelette' }).click()
  await page.locator('.result-title').waitFor()
  expect((await page.locator('.result .stat').count()) >= 6, 'trop peu de caractéristiques')
})

await step('Thème, pied de page, puis déconnexion', async () => {
  const toggle = page.locator('button[aria-label^="Thème"]').first()
  for (let i = 0; i < 3 && !(await toggle.getAttribute('aria-label')).startsWith('Thème sombre'); i++) await toggle.click()
  const dark = await page.locator('.v-application').evaluate((el) => el.classList.contains('v-theme--dark'))
  expect(dark, 'le thème sombre ne s\'applique pas')
  expect(await page.locator('.footer-bar a[href="/conditions"]').count() === 1, 'lien des conditions absent du pied de page')
  await page.locator('.user-chip').click()
  expect(await page.locator('.v-overlay').getByText('Conditions et confidentialité').count() === 0, 'les conditions sont encore dans le menu')
  await page.getByText('Déconnexion').click()
  await page.waitForURL(BASE + '/')
  await page.goto(BASE + '/profil')
  await page.waitForURL(/next=/)
})

await step('Mobile : navigation du bas', async () => {
  const m = await newPage({ width: 390, height: 844 })
  await m.goto(BASE + '/api/login')
  await m.goto(BASE + '/voliere')
  await m.locator('.event-row').first().waitFor()
  await m.locator('.v-bottom-navigation').getByText('Coteries').click()
  await m.waitForURL(/\/coteries$/)
  await m.locator('.v-list-item', { hasText: 'Les Chasseurs du Nord' }).click()
  await m.getByText('Toutes les coteries').waitFor()
})

await browser.close()
for (const [s, n] of results) console.log(s, n)
if (pageErrors.length) console.log('\nErreurs JS :\n' + [...new Set(pageErrors)].join('\n'))
console.log(`\n${results.filter((r) => r[0] === 'OK ').length}/${results.length} parcours réussis`)
