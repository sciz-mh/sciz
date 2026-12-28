<template>
  <v-tooltip :text="'Thème ' + label + ' (cliquer pour changer)'" location="bottom">
    <template #activator="{ props: tip }">
      <v-btn v-bind="tip" variant="text" :size="size" icon :aria-label="'Thème ' + label + ', cliquer pour changer'" @click="cycle">
        <span v-if="prefs.mode === 'mh'" class="troll" :style="{ maskImage: `url(&quot;${image('troll-silhouette')}&quot;)` }" /><v-icon v-else :icon="icon" />
      </v-btn>
    </template>
  </v-tooltip>
</template>

<script setup>
// Bouton discret : chaque clic passe au thème suivant (clair → sombre → MountyHall).
import { computed } from 'vue'
import { mdiWhiteBalanceSunny, mdiWeatherNight } from '@mdi/js'
import { image } from '../lib/images'
import { prefs } from '../lib/prefs'

defineProps({ size: { type: String, default: 'default' } })

const ORDER = ['light', 'dark', 'mh']
const icon = computed(() => ({ light: mdiWhiteBalanceSunny, dark: mdiWeatherNight })[prefs.mode])
const label = computed(() => ({ light: 'clair', dark: 'sombre', mh: 'MountyHall' })[prefs.mode])
const cycle = () => { prefs.mode = ORDER[(ORDER.indexOf(prefs.mode) + 1) % ORDER.length] }
</script>

<style scoped>
/* Silhouette peinte de la couleur du bouton, comme les autres icônes */
.troll { width: 26px; height: 26px; background: currentColor; mask: center / contain no-repeat; }
</style>
