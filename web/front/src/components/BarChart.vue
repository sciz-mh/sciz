<template>
  <v-card class="card-outlined pa-4">
    <div class="font-weight-medium">{{ title }}</div>
    <!-- Valeur survolée (ou touchée, ou atteinte au clavier), sinon la légende -->
    <div class="text-body-small text-medium-emphasis lecture" aria-live="polite">
      <template v-if="actif !== null">{{ points[actif].long }} : <b>{{ fmt(points[actif].n) }}</b> {{ unit }}</template>
      <template v-else>{{ note }}</template>
    </div>
    <div class="plot" role="group" :aria-label="title" @mouseleave="actif = null">
      <div v-if="average" class="moyenne" :style="{ bottom: (100 * average) / max + '%' }"><span>Moyenne {{ fmtMoy(average) }}</span></div>
      <button
        v-for="(p, i) in points" :key="i" type="button" class="col" :aria-label="`${p.long} : ${fmt(p.n)} ${unit}`"
        @mouseenter="actif = i" @focus="actif = i" @blur="actif = null" @click="actif = i"
      >
        <span class="barre" :class="{ pale: choisie && p.debut !== selected }" :style="{ height: (100 * p.n) / max + '%' }" />
      </button>
    </div>
    <div class="axe" aria-hidden="true"><span v-for="(p, i) in points" :key="i">{{ montre(i) ? p.court : '' }}</span></div>
  </v-card>
</template>

<script setup>
// Barres verticales. points : [{ n, court, long, debut }] ; selected : « debut » de la période choisie
import { computed, ref, watch } from 'vue'
import { useDisplay } from 'vuetify'
import { fmt, fmtMoy } from '../lib/stats'

const props = defineProps({
  title: { type: String, required: true },
  points: { type: Array, required: true },
  unit: { type: String, default: '' },
  note: { type: String, default: '' },
  average: { type: Number, default: 0 },
  selected: { type: String, default: '' },
})
const { smAndUp } = useDisplay()
const actif = ref(null)
const choisie = computed(() => props.points.some((p) => p.debut && p.debut === props.selected))   // période ancienne : absente de la courbe
watch(() => props.points, () => { actif.value = null })
const max = computed(() => Math.max(1, props.average, ...props.points.map((p) => p.n)) * 1.08)
// Pas plus de 13 libellés (7 sur mobile) sous l'axe, le dernier toujours
const montre = (i) => props.points.length === 24 || (props.points.length - 1 - i) % Math.ceil(props.points.length / (smAndUp.value ? 13 : 7)) === 0
</script>

<style scoped>
.lecture { min-height: 1.5em; margin-bottom: 8px; }
.plot { position: relative; display: flex; align-items: stretch; height: 150px; border-bottom: 1px solid rgba(var(--v-border-color), 0.3); }
.col { flex: 1 1 0; min-width: 0; display: flex; align-items: flex-end; justify-content: center; padding: 0 1px; cursor: default; background: none; border: 0; }
.col:hover, .col:focus-visible { background: rgba(var(--v-theme-on-surface), 0.05); outline: none; }
.barre { width: 100%; max-width: 24px; border-radius: 4px 4px 0 0; background: rgb(var(--v-theme-primary)); }
.barre.pale { opacity: 0.45; }
.moyenne { position: absolute; left: 0; right: 0; border-top: 1.5px dashed rgba(var(--v-theme-on-surface), 0.5); pointer-events: none; z-index: 1; }
.moyenne span { position: absolute; right: 0; bottom: 2px; font-size: 0.72rem; padding: 0 4px; border-radius: 4px; background: rgba(var(--v-theme-surface), 0.85); }
.axe { display: flex; font-size: 0.72rem; margin-top: 4px; color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity)); }
.axe span { flex: 1 1 0; min-width: 0; display: flex; justify-content: center; white-space: nowrap; }
</style>
