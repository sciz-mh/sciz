<template>
  <v-card class="card-outlined pa-5">
    <div class="d-flex align-center ga-2">
      <div class="section-title">{{ title }}</div>
      <v-spacer />
      <v-chip v-if="active" size="small" variant="tonal" color="primary">{{ summary }}</v-chip>
    </div>
    <p class="text-body-medium text-medium-emphasis mb-4">{{ text }}</p>

    <div class="block">
      <div class="block-title">Catégories partagées</div>
      <div class="chips">
        <v-chip
          v-for="t in EVENT_TYPES" :key="t.sciz"
          :variant="hidden(t.sciz) ? 'outlined' : 'tonal'"
          :class="{ off: hidden(t.sciz) }"
          :prepend-icon="hidden(t.sciz) ? mdiEyeOffOutline : mdiCheck"
          size="small"
          @click="toggleType(t.sciz)"
        >{{ t.label }}</v-chip>
      </div>
    </div>

    <div class="block">
      <div class="block-title">Mots masqués</div>
      <v-text-field
        v-model="newWord" density="compact" hide-details placeholder="Ex. : déplacement" :prepend-inner-icon="mdiTextSearch"
        class="word-input" @keydown.enter.prevent="addWord"
      >
        <template #append-inner>
          <v-btn size="small" variant="text" :disabled="!newWord.trim()" @click="addWord">Ajouter</v-btn>
        </template>
      </v-text-field>
      <div v-if="f.mots.length" class="words">
        <div v-for="(m, i) in f.mots" :key="m.mot" class="word">
          <span class="word-text">{{ m.mot }}</span>
          <v-btn-toggle :model-value="flags(m)" multiple density="compact" variant="text" divided class="word-flags" @update:model-value="setFlags(m, $event)">
            <v-btn value="casse" size="x-small" :title="m.casse ? 'Respecte les majuscules' : 'Ignore les majuscules'">Aa</v-btn>
            <v-btn value="accents" size="x-small" :title="m.accents ? 'Respecte les accents' : 'Ignore les accents'">é</v-btn>
          </v-btn-toggle>
          <v-btn :icon="mdiClose" size="x-small" variant="text" :aria-label="'Retirer ' + m.mot" @click="removeWord(i)" />
        </div>
      </div>
      <div class="text-body-small text-medium-emphasis mt-2">
        Une notification qui contient un de ces mots n'est pas partagée. Par défaut, ni les majuscules ni les accents ne comptent ;
        activez <b>Aa</b> ou <b>é</b> pour les respecter.
      </div>
    </div>

    <div class="block mb-0">
      <div class="block-title">S'applique à</div>
      <div class="chips">
        <v-chip
          v-for="c in targets" :key="c.id"
          :variant="applies(c.id) ? 'tonal' : 'outlined'"
          :color="applies(c.id) ? 'primary' : undefined"
          size="small"
          @click="toggleTarget(c.id)"
        >
          <template #prepend>
            <img v-if="c.logo" :src="c.logo" alt="" class="target-logo">
            <v-icon v-else :icon="c.icon || mdiBat" size="16" class="mr-1" />
          </template>
          {{ c.label }}
        </v-chip>
      </div>
      <div v-if="active && !f.cibles.length" class="text-body-small text-warning mt-2">Aucune cible : les filtres ne s'appliquent nulle part.</div>
    </div>
  </v-card>
</template>

<script setup>
import { computed, ref } from 'vue'
import { mdiCheck, mdiClose, mdiEyeOffOutline, mdiTextSearch, mdiBat, mdiBellRingOutline } from '@mdi/js'
import { EVENT_TYPES } from '../lib/events'
import { image } from '../lib/images'

const props = defineProps({
  modelValue: { type: Object, default: null },
  hooks: { type: Array, default: () => [] },
  title: { type: String, required: true },
  text: { type: String, default: '' },
  voliere: { type: Boolean, default: true },   // coterie privée : seules les intégrations se filtrent
})
const emit = defineEmits(['update:modelValue'])

const targets = computed(() => [
  ...(props.voliere ? [{ id: 'voliere', label: 'Volière' }] : []),
  { id: 'desktop', label: 'Desktop', icon: mdiBellRingOutline },
  ...props.hooks.map((h) => (h.type === 'Mountyzilla'   // en base, l'extension du jeu garde l'ancien nom
    ? { id: h.id, label: 'MountyHall', logo: image('logo-mh') } : { id: h.id, label: h.type, logo: image('logo-' + h.type.toLowerCase()) })),
])

const f = computed(() => ({ types_exclus: [], mots: [], cibles: targets.value.map((c) => c.id), ...(props.modelValue || {}) }))
const save = (patch) => emit('update:modelValue', { ...f.value, ...patch })

const hidden = (t) => f.value.types_exclus.includes(t)
const toggleType = (t) => save({ types_exclus: hidden(t) ? f.value.types_exclus.filter((x) => x !== t) : [...f.value.types_exclus, t] })

const newWord = ref('')
function addWord () {
  const mot = newWord.value.trim()
  newWord.value = ''
  if (mot && !f.value.mots.some((m) => m.mot === mot)) save({ mots: [...f.value.mots, { mot, casse: false, accents: false }] })
}
const removeWord = (i) => save({ mots: f.value.mots.filter((_, j) => j !== i) })
const flags = (m) => [m.casse && 'casse', m.accents && 'accents'].filter(Boolean)
const setFlags = (m, v) => save({ mots: f.value.mots.map((x) => (x === m ? { ...x, casse: v.includes('casse'), accents: v.includes('accents') } : x)) })

const applies = (id) => f.value.cibles.includes(id)
const toggleTarget = (id) => save({ cibles: applies(id) ? f.value.cibles.filter((x) => x !== id) : [...f.value.cibles, id] })

const active = computed(() => f.value.types_exclus.length || f.value.mots.length)
const summary = computed(() => {
  const n = f.value.types_exclus.length + f.value.mots.length
  return n + (n > 1 ? ' filtres actifs' : ' filtre actif')
})
</script>

<style scoped>
.block { margin-bottom: 20px; }
.block-title { font-weight: 500; margin-bottom: 8px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.off { opacity: 0.6; text-decoration: line-through; }
.word-input { max-width: 420px; }
.words { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.word {
  display: flex; align-items: center; gap: 4px; padding: 2px 2px 2px 12px; border-radius: 999px;
  border: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.word-text { font-weight: 500; }
.word-flags { height: 24px !important; }
.target-logo { width: 16px; height: 16px; object-fit: contain; margin-right: 6px; }
</style>
