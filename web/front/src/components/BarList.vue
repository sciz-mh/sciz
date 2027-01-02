<template>
  <v-card class="card-outlined pa-4">
    <div class="d-flex align-center flex-wrap ga-2 mb-2">
      <div class="font-weight-medium">{{ title }}</div>
      <v-spacer />
      <slot name="action" />
    </div>
    <slot name="totaux" />
    <div v-if="note" class="text-body-small text-medium-emphasis mb-3">{{ note }}</div>
    <ul v-if="items.length" class="liste">
      <li v-for="i in shown" :key="i.nom" :tabindex="i.lignes?.length ? 0 : undefined" :class="{ survol: i.lignes?.length }" :aria-expanded="i.lignes?.length ? deplie === i.nom : undefined" @click="bascule(i)" @keydown.enter="bascule(i)">
        <v-tooltip v-if="i.lignes?.length" activator="parent" location="top" open-on-focus max-width="340">
          <div class="font-weight-bold mb-1">{{ i.nom }}</div>
          <div v-for="l in i.lignes" :key="l[0]" class="ligne-detail"><span>{{ l[0] }}</span><b>{{ l[1] }}</b></div>
        </v-tooltip>
        <span class="nom">{{ i.nom }}</span>
        <span class="val">{{ fmt(i.n) }}{{ unit }}<span v-if="i.detail" class="detail">{{ i.detail }}</span></span>
        <span class="piste" aria-hidden="true"><span class="barre" :style="{ width: Math.max((100 * i.n) / max, 0.5) + '%' }" /></span>
        <div v-if="deplie === i.nom && i.lignes?.length" class="deplie">
          <div v-for="l in i.lignes" :key="l[0]" class="ligne-detail"><span>{{ l[0] }}</span><b>{{ l[1] }}</b></div>
        </div>
      </li>
    </ul>
    <div v-else class="text-medium-emphasis">{{ empty }}</div>
    <v-btn v-if="items.length > limit" variant="text" size="small" class="mt-2" @click="tout = !tout">{{ tout ? 'Réduire' : `Tout afficher (${items.length})` }}</v-btn>
  </v-card>
</template>

<script setup>
// Classement : nom, valeur et barre proportionnelle. items : [{ nom, n, detail, lignes }] ; lignes : détail au survol, ou déplié d'un clic (téléphone), [[libellé, valeur]]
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
const deplie = ref(null)
const bascule = (i) => { deplie.value = deplie.value === i.nom ? null : i.nom }
const shown = computed(() => (tout.value ? props.items : props.items.slice(0, props.limit)))
const max = computed(() => props.full || Math.max(1, ...props.items.map((i) => i.n)))
</script>

<style scoped>
.liste { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 9px; }
.liste li { display: grid; grid-template-columns: 1fr auto; column-gap: 10px; font-size: 0.9rem; line-height: 1.3; }
.deplie { grid-column: 1 / -1; margin: 8px 0 4px; padding: 8px 12px; border-radius: 6px; font-size: 0.85rem; background: rgba(var(--v-theme-on-surface), 0.05); }
.survol { cursor: pointer; border-radius: 4px; }
.survol:hover { background: rgba(var(--v-theme-on-surface), 0.04); }
.ligne-detail { display: flex; justify-content: space-between; gap: 18px; font-variant-numeric: tabular-nums; }
.ligne-detail b { white-space: nowrap; }
.nom { overflow-wrap: anywhere; min-width: 0; }
.val { font-weight: 600; font-variant-numeric: tabular-nums; }
.detail { margin-left: 5px; font-weight: 400; color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity)); }
.piste { grid-column: 1 / -1; height: 6px; margin-top: 3px; border-radius: 0 3px 3px 0; background: rgba(var(--v-theme-primary), 0.1); }
.barre { display: block; height: 100%; border-radius: 0 3px 3px 0; background: rgb(var(--v-theme-primary)); }
</style>
