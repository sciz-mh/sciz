<template>
  <div class="d-flex align-center flex-wrap ga-3">
    <v-btn-toggle v-model="gran" mandatory density="compact" variant="outlined" divided color="primary">
      <v-btn v-for="g in GRANS" :key="g.value" :value="g.value" size="small" :title="g.titre" :aria-label="g.titre" :class="{ infini: g.titre }">{{ g.label }}</v-btn>
    </v-btn-toggle>
    <v-text-field v-if="gran === 'jour'" v-model="jour" type="date" :min="FIRST_YEAR + '-01-01'" :max="iso(today)" density="compact" hide-details class="picker" aria-label="Jour" />
    <v-select v-else-if="gran !== 'tout'" v-model="debut" :items="options" density="compact" hide-details class="picker" aria-label="Période" />
  </div>
</template>

<script setup>
// v-model : { gran, debut } de la période choisie
import { computed, ref, watch } from 'vue'
import { GRANS, iso } from '../lib/stats'

const FIRST_YEAR = 2021   // premier événement gardé en base
const model = defineModel({ type: Object, required: true })
const today = new Date()

function monday (d) {
  const m = new Date(d.getFullYear(), d.getMonth(), d.getDate())
  m.setDate(m.getDate() - ((m.getDay() + 6) % 7))
  return m
}

const gran = ref(model.value.gran)
const jour = ref(iso(today))
const debut = ref(null)
// Les périodes proposées, de la plus récente à la plus ancienne
const options = computed(() => {
  const list = []
  if (gran.value === 'semaine') {
    for (let i = 0, m = monday(today); i < 104; i++, m.setDate(m.getDate() - 7))
      list.push({ value: iso(m), title: 'Semaine du ' + m.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' }) })
  } else if (gran.value === 'mois') {
    for (let d = new Date(today.getFullYear(), today.getMonth(), 1); d.getFullYear() >= FIRST_YEAR; d.setMonth(d.getMonth() - 1)) {
      const t = d.toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' })
      list.push({ value: iso(d), title: t.charAt(0).toUpperCase() + t.slice(1) })
    }
  } else {
    for (let y = today.getFullYear(); y >= FIRST_YEAR; y--) list.push({ value: `${y}-01-01`, title: String(y) })
  }
  return list
})
watch(gran, () => { if (!['jour', 'tout'].includes(gran.value)) debut.value = options.value[0].value }, { immediate: true })
watch([gran, debut, jour], () => {
  const d = gran.value === 'tout' ? '' : gran.value === 'jour' ? jour.value : debut.value
  if (d !== null) model.value = { gran: gran.value, debut: d }
}, { immediate: true })
</script>

<style scoped>
.infini { font-size: 1.3rem; }
.picker { max-width: 220px; min-width: 190px; }
</style>
