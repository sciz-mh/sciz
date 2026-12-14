<template>
  <v-app>
    <AppShell v-if="shell">
      <router-view />
    </AppShell>
    <router-view v-else />
    <v-snackbar-queue v-model="toasts" location="bottom" :timeout="4000" :total-visible="3" display-strategy="overflow" closable close-text="Fermer" />
  </v-app>
</template>

<script setup>
import { computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useTheme } from 'vuetify'
import AppShell from './components/AppShell.vue'
import { toasts } from './lib/notify'
import { prefs } from './lib/prefs'
import { isAuthenticated } from './lib/session'

const route = useRoute()
const theme = useTheme()

// Le cadre de navigation n'apparaît que pour un utilisateur connecté (pas sur l'accueil ni la 404 publique)
const shell = computed(() => route.name && !route.meta.public && isAuthenticated())

watch(() => prefs.mode, (mode) => theme.change(mode), { immediate: true })
</script>
