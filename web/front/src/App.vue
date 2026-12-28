<template>
  <v-app>
    <AppShell v-if="shell">
      <router-view />
    </AppShell>
    <router-view v-else />
    <v-snackbar-queue v-model="toasts" location="top end" :timeout="3000" :total-visible="3" display-strategy="overflow" closable close-text="✕" class="toasts" />
  </v-app>
</template>

<script setup>
import { computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useTheme } from 'vuetify'
import AppShell from './components/AppShell.vue'
import { toasts } from './lib/notify'
import { prefs } from './lib/prefs'
import { apercu, isAuthenticated } from './lib/session'

const route = useRoute()
const theme = useTheme()

// Le cadre de navigation n'apparaît que pour un utilisateur connecté (pas sur l'accueil ni la 404 publique)
const shell = computed(() => route.name && !route.meta.public && isAuthenticated() && !apercu)

watch(() => prefs.mode, (mode) => theme.change(apercu ? 'mh' : mode), { immediate: true })

// Page intégrée au jeu : un double clic réduit sa fenêtre, sauf là où il sert déjà (carte, boutons, champs)
if (apercu) {
  document.addEventListener('dblclick', (e) => {
    if (e.target.closest('canvas, a, button, input, textarea, select, summary, label, [contenteditable], .v-field, .v-slider')) return
    getSelection().removeAllRanges()
    window.parent.postMessage({ sciz_reduit: true }, '*')
  })
}
</script>

<style>
/* Notifications : petites, en haut à droite (sous la barre du haut sur mobile) */
.toasts .v-snackbar__wrapper { min-width: 0; max-width: 360px; min-height: 0; margin: 12px 16px; border-radius: 10px; }
.toasts .v-snackbar__content { font-size: 0.85rem; padding: 8px 4px 8px 14px; line-height: 1.35; }
.toasts .v-snackbar__actions { margin-inline-end: 4px; }
.toasts .v-snackbar__actions .v-btn { min-width: 0; padding: 0 8px; height: 28px; font-size: 0.85rem; }
@media (max-width: 959px) {
  .toasts { margin-top: 56px; }
  .toasts .v-snackbar__wrapper { margin: 8px 10px; }
}
</style>
