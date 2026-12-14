<template>
  <v-tooltip :text="'Thème ' + label + ' (cliquer pour changer)'" location="bottom">
    <template #activator="{ props: tip }">
      <v-btn v-bind="tip" variant="text" :size="size" :icon="icon" :aria-label="'Thème ' + label + ', cliquer pour changer'" @click="cycle" />
    </template>
  </v-tooltip>
</template>

<script setup>
// Bouton discret : chaque clic passe au thème suivant (auto → clair → sombre).
import { computed } from 'vue'
import { mdiWhiteBalanceSunny, mdiWeatherNight, mdiThemeLightDark } from '@mdi/js'
import { prefs } from '../lib/prefs'

defineProps({ size: { type: String, default: 'default' } })

const ORDER = ['system', 'light', 'dark']
const icon = computed(() => ({ light: mdiWhiteBalanceSunny, dark: mdiWeatherNight, system: mdiThemeLightDark })[prefs.mode])
const label = computed(() => ({ light: 'clair', dark: 'sombre', system: 'automatique' })[prefs.mode])
const cycle = () => { prefs.mode = ORDER[(ORDER.indexOf(prefs.mode) + 1) % ORDER.length] }
</script>
