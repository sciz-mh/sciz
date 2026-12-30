import { fileURLToPath, URL } from 'node:url'
import { readFileSync, writeFileSync } from 'node:fs'
import { defineConfig, transformWithOxc } from 'vite'
import vue from '@vitejs/plugin-vue'
import vuetify from 'vite-plugin-vuetify'
import mockApi from './mock/plugin.js'

// L'extension du jeu tourne aussi sur de vieux téléphones : un seul « ||= » ou « ?. » inconnu y bloque tout le script.
const extension = {
  name: 'sciz-extension',
  apply: 'build',
  async closeBundle () {
    for (const fichier of ['sciz.js', 'sciz.dev.js']) {   // la production, et la version de travail (voir README)
      const source = readFileSync(new URL('./public/' + fichier, import.meta.url), 'utf8')
      const { code } = await transformWithOxc(source, fichier, { target: 'es2019', sourcemap: false })
      const entete = source.slice(0, source.indexOf('==/UserScript==') + 16)   // lu par Tampermonkey, doit rester en tête
      writeFileSync(new URL('../dist-public/static/' + fichier, import.meta.url), entete + code.replace(entete, ''))
    }
  },
}

// Production : la sortie va dans web/dist-public, que nginx sert sous /static
// et dont Flask rend index.html comme template (voir scripts/post-build.mjs).
// public/ contient les icônes d'événements sans empreinte : l'API des intégrations
// renvoie leur nom (event.icon()) et les clients les chargent sous /static/<nom>.
// Développement : `npm run dev:mock` sert une fausse API (mock/) avec des données inventées.
export default defineConfig(({ command }) => ({
  base: command === 'build' ? '/static/' : '/',
  plugins: [
    vue(),
    vuetify({ autoImport: true }),
    process.env.SCIZ_MOCK ? mockApi() : null,
    extension,
  ],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  build: {
    outDir: '../dist-public/static',
    emptyOutDir: true,
    assetsDir: '',
    chunkSizeWarningLimit: 700,
  },
  server: { port: 5173 },
}))
