import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vuetify from 'vite-plugin-vuetify'
import mockApi from './mock/plugin.js'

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
