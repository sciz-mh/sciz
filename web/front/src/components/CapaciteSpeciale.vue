<template>
  <div class="capa">
    <div class="capa-nom">{{ capacite.nom }}</div>
    <div v-if="capacite.effets.length" class="capa-effets">
      <span class="capa-label">Affecte</span>
      <v-chip v-for="e in capacite.effets" :key="e" size="x-small" variant="tonal" color="primary" label>{{ e }}</v-chip>
    </div>
    <div v-if="capacite.duree || capacite.portee" class="capa-meta">
      <span v-if="capacite.duree"><v-icon :icon="mdiTimerSandComplete" size="14" />{{ capacite.duree }}</span>
      <span v-if="capacite.portee"><v-icon :icon="mdiTarget" size="14" />{{ capacite.portee }}</span>
    </div>
  </div>
</template>

<script setup>
import { mdiTimerSandComplete, mdiTarget } from '@mdi/js'

defineProps({ capacite: { type: Object, required: true } })
</script>

<style scoped>
.capa { display: flex; flex-direction: column; gap: 4px; align-items: flex-start; padding: 2px 0; }
.capa-nom { font-weight: 650; }
.capa-effets { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }
.capa-label { font-size: 0.8em; opacity: 0.65; margin-right: 2px; font-weight: 400; }
.capa-meta { display: flex; gap: 12px; font-size: 0.85em; opacity: 0.8; font-weight: 400; }
.capa-meta span { display: inline-flex; align-items: center; gap: 3px; }
</style>
