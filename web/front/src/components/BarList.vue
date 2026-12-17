<template>
  <v-card class="card-outlined pa-4">
    <div class="d-flex align-center flex-wrap ga-2 mb-2">
      <div class="font-weight-medium">{{ title }}</div>
      <v-spacer />
      <slot name="action" />
    </div>
    <div v-if="note" class="text-body-small text-medium-emphasis mb-3">{{ note }}</div>
    <ul v-if="items.length" class="liste">
      <li v-for="i in shown" :key="i.nom">
        <span class="nom">{{ i.nom }}</span>
        <span class="val">{{ fmt(i.n) }}{{ unit }}<span v-if="i.detail" class="detail">{{ i.detail }}</span></span>
        <span class="piste" aria-hidden="true"><span class="barre" :style="{ width: Math.max((100 * i.n) / max, 0.5) + '%' }" /></span>
      </li>
    </ul>
    <div v-else class="text-medium-emphasis">{{ empty }}</div>
    <v-btn v-if="items.length > limit" variant="text" size="small" class="mt-2" @click="tout = !tout">{{ tout ? 'Réduire' : `Tout afficher (${items.length})` }}</v-btn>
  </v-card>
</template>

<script setup>
// Classement : nom, valeur et barre proportionnelle. items : [{ nom, n, detail }]
import { computed, ref } from 'vue'
import { fmt } from '../lib/stats'

const props = defineProps({
  title: { type: String, required: true },
  items: { type: Array, default: () => [] },
  unit: { type: String, default: '' },
  note: { type: String, default: '' },
  empty: { type: String, default: 'Rien sur cette période.' },
  limit: { type: Number, default: 10 },
  full: { type: Number, default: 0 },   // valeur d'une barre pleine (100 pour un pourcentage)
})
const tout = ref(false)
const shown = computed(() => (tout.value ? props.items : props.items.slice(0, props.limit)))
const max = computed(() => props.full || Math.max(1, ...props.items.map((i) => i.n)))
</script>

<style scoped>
.liste { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 9px; }
.liste li { display: grid; grid-template-columns: 1fr auto; column-gap: 10px; font-size: 0.9rem; line-height: 1.3; }
.nom { overflow-wrap: anywhere; min-width: 0; }
.val { font-weight: 600; font-variant-numeric: tabular-nums; }
.detail { margin-left: 5px; font-weight: 400; color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity)); }
.piste { grid-column: 1 / -1; height: 6px; margin-top: 3px; border-radius: 0 3px 3px 0; background: rgba(var(--v-theme-primary), 0.1); }
.barre { display: block; height: 100%; border-radius: 0 3px 3px 0; background: rgb(var(--v-theme-primary)); }
</style>
