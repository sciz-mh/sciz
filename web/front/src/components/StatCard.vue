<template>
  <v-card class="card-outlined pa-4">
    <div class="d-flex align-center ga-2">
      <img v-if="logo" :src="logo" alt="" class="logo">
      <div class="label">{{ label }}</div>
      <v-spacer />
      <slot name="action" />
    </div>
    <div class="value" :class="{ texte: typeof value === 'string' && value.length > 12 }">
      {{ loading ? '…' : value ?? fmt(stat?.[0]) }}<span v-if="unit && !loading" class="unit">{{ unit }}</span>
      <span v-if="delta && !loading" class="delta" :class="delta.cls" :title="delta.title">{{ delta.text }}</span>
    </div>
    <div v-if="!loading && (moyenne || note)" class="text-body-small text-medium-emphasis">
      <div v-if="moyenne" :title="moyenne.title">{{ moyenne.text }}</div>
      <div v-if="note">{{ note }}</div>
    </div>
  </v-card>
</template>

<script setup>
// stat : [période, période précédente, total des périodes de la moyenne] ; sur : nombre de ces périodes
import { computed } from 'vue'
import { fmt, fmtMoy, granOf } from '../lib/stats'

const props = defineProps({
  label: { type: String, required: true },
  stat: { type: Array, default: null },
  sur: { type: Number, default: 0 },
  gran: { type: String, default: 'mois' },
  value: { type: [String, Number], default: null },
  unit: { type: String, default: '' },
  note: { type: String, default: '' },
  logo: { type: String, default: '' },
  inverse: Boolean,   // une hausse est une mauvaise nouvelle
  loading: Boolean,
})
const delta = computed(() => {
  if (!props.stat) return null
  const [cur, prev] = props.stat
  if (!prev) return null
  const p = Math.round(((cur - prev) / prev) * 100)
  const bon = props.inverse ? p < 0 : p > 0
  return { text: (p > 0 ? '+' : '') + p + ' %', cls: p ? (bon ? 'up' : 'down') : '', title: 'Période précédente : ' + fmt(prev) }
})
const moyenne = computed(() => {
  const g = granOf(props.gran)
  if (!props.stat || !props.sur || !g?.par) return null   // pas de moyenne « depuis le début »
  return { text: `Moyenne : ${fmtMoy(props.stat[2] / props.sur)} ${g.par}`, title: props.sur > 1 ? 'Sur les ' + g.sur(props.sur) : 'Sur une seule période complète' }
})
</script>

<style scoped>
.label { font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.04em; color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity)); }
.value { font-size: 1.6rem; font-weight: 700; margin: 4px 0 2px; overflow-wrap: anywhere; }
.value.texte { font-size: 1.1rem; line-height: 1.35; padding: 5px 0; }
.unit { margin-left: 5px; font-size: 0.9rem; font-weight: 400; color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity)); }
.logo { width: 18px; height: 18px; object-fit: contain; }
.delta { margin-left: 8px; font-size: 0.8rem; font-weight: 600; padding: 1px 6px; border-radius: 6px; background: rgba(var(--v-theme-on-surface), 0.06); vertical-align: middle; white-space: nowrap; }
.delta.up { color: rgb(var(--v-theme-success)); background: rgba(var(--v-theme-success), 0.1); }
.delta.down { color: rgb(var(--v-theme-error)); background: rgba(var(--v-theme-error), 0.1); }
</style>
