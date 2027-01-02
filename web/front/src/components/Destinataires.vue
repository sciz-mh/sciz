<template>
  <div>
    <v-text-field v-model="q" placeholder="Chercher un nom ou un numéro" aria-label="Chercher un trõll ou un groupe" density="compact" hide-details clearable class="mb-2" @keydown.enter.prevent />
    <div v-if="tousGroupes.length" class="cases">
      <v-checkbox
        v-for="g in tousGroupes.filter((x) => trouve(x.nom))" :key="g.id" :model-value="groupes" :value="g.id" density="compact" hide-details
        :disabled="disabled" :label="`Groupe ${g.nom} (${g.trolls.length})`" class="groupe" @update:model-value="$emit('update:groupes', $event)"
      />
    </div>
    <div v-if="raccourcis" class="raccourcis" role="group" aria-label="Ajouter plusieurs trõlls">
      <v-select v-for="[cle, label, choix] in listes" :key="cle" :model-value="null" :items="choix" :label="label" density="compact" hide-details @update:model-value="(v) => ajoute((t) => t[cle] === v)" />
      <div class="niveau">
        <span>Niveau</span>
        <v-select v-model="sens" :items="['>', '<']" density="compact" hide-details aria-label="Plus ou moins que ce niveau" />
        <v-text-field v-model.number="niveau" type="number" min="1" max="99" density="compact" hide-details aria-label="Niveau" @keydown.enter.prevent="ajoute(parNiveau)" />
        <v-btn size="small" variant="tonal" :disabled="!membres.some(parNiveau)" @click="ajoute(parNiveau)">Ajouter ({{ membres.filter(parNiveau).length }})</v-btn>
      </div>
    </div>
    <div class="d-flex align-center ga-2 my-1">
      <v-btn size="x-small" variant="tonal" :disabled="disabled" @click="$emit('update:trolls', [...new Set([...trolls, ...affiches.map((t) => t.id)])])">Tous</v-btn>
      <v-btn size="x-small" variant="tonal" :disabled="disabled" @click="$emit('update:trolls', [])">Aucun</v-btn>
      <span class="text-body-small text-medium-emphasis">{{ trolls.length }} trõll{{ trolls.length > 1 ? 's' : '' }} coché{{ trolls.length > 1 ? 's' : '' }}</span>
    </div>
    <div class="cases">
      <v-checkbox
        v-for="t in affiches" :key="t.id" :model-value="compris.has(t.id) || trolls.includes(t.id)" :disabled="disabled || compris.has(t.id)" density="compact" hide-details
        :label="`${t.nom} (${t.id})`" @update:model-value="(oui) => $emit('update:trolls', oui ? [...trolls, t.id] : trolls.filter((i) => i !== t.id))"
      >
        <template v-if="raccourcis" #label>{{ t.nom }} ({{ t.id }})<span class="qui">{{ [t.race, t.niv].filter(Boolean).join(' ') }}</span></template>
      </v-checkbox>
    </div>
  </div>
</template>

<script setup>
// Choix de trõlls de la coterie, et de ses groupes si on les propose
import { computed, ref } from 'vue'
import { plat } from '../lib/carte'

const props = defineProps({ membres: { type: Array, required: true }, trolls: { type: Array, required: true }, groupes: { type: Array, default: () => [] }, tousGroupes: { type: Array, default: () => [] }, raccourcis: Boolean, disabled: Boolean })
const emit = defineEmits(['update:trolls', 'update:groupes'])

// Recherche sans accents ni majuscules, sur le nom et le numéro
const q = ref('')
const trouve = (texte) => plat(texte).includes(plat(q.value).trim())
const affiches = computed(() => props.membres.filter((t) => trouve(`${t.nom} (${t.id})`)))
// Membres déjà compris dans un groupe coché : cochés et grisés
const compris = computed(() => new Set(props.tousGroupes.filter((g) => props.groupes.includes(g.id)).flatMap((g) => g.trolls)))
// Raccourcis : cochent en plus tous les membres d'une race, d'une guilde ou d'un niveau
const listes = computed(() => [['race', 'Tous les…'], ['guilde', 'Tous les membres de…']].map(([cle, label]) => {
  const n = {}
  for (const t of props.membres) if (t[cle]) n[t[cle]] = (n[t[cle]] || 0) + 1
  return [cle, label, Object.keys(n).sort((a, b) => a.localeCompare(b, 'fr')).map((v) => ({ value: v, title: `${v} (${n[v]})` }))]
}).filter((l) => l[2].length))
const sens = ref('>')
const niveau = ref(30)
const parNiveau = (t) => !!t.niv && niveau.value !== '' && (sens.value === '>' ? t.niv > niveau.value : t.niv < niveau.value)
const ajoute = (critere) => emit('update:trolls', props.membres.filter((t) => props.trolls.includes(t.id) || critere(t)).map((t) => t.id))
</script>

<style scoped>
.raccourcis { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 14px; margin: 4px 0 14px; }
.niveau { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
.niveau > .v-input { flex: 0 0 70px; }
.cases { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); }
.cases :deep(.v-label) { font-size: 0.8rem; line-height: 1.2; overflow-wrap: anywhere; }
.cases :deep(.v-selection-control) { min-height: 26px; --v-selection-control-size: 24px; }
.cases :deep(.v-icon) { font-size: 18px; }
.qui { margin-left: 6px; font-size: 0.72rem; white-space: nowrap; opacity: 0.75; }
.groupe :deep(.v-label) { font-weight: 600; opacity: 1; }
</style>
