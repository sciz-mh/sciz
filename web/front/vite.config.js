import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vuetify from 'vite-plugin-vuetify'
import mockApi from './mock/plugin.js'

// Production : la sortie va dans web/dist-public, que nginx sert sous /static
// et dont Flask rend index.html comme template (voir scripts/post-build.mjs).
// emptyOutDir: false garde les fichiers de l'ancien site, qui peuvent être
// appelés de l'extérieur (icônes sans empreinte, par exemple).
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
    emptyOutDir: false,
    assetsDir: '',
    chunkSizeWarningLimit: 700,
  },
  server: { port: 5173 },
}))
