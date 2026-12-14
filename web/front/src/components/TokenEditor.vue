<template>
  <div class="token-editor">
    <div class="tokens" @dragover.prevent>
      <span
        v-for="(t, i) in modelValue"
        :key="i + ':' + t"
        class="token"
        :class="isToken(t) ? 'is-attr' : 'is-text'"
        :style="isToken(t) ? { '--tok': `var(--v-theme-${colorOf(t)})` } : null"
        draggable="true"
        @dragstart="dragFrom = i"
        @drop.prevent="dropOn(i)"
        @dragend="dragFrom = null"
      >
        <span class="token-label">{{ isToken(t) ? label(t) : visible(t) }}</span>
        <button type="button" class="token-x" :aria-label="'Retirer ' + (isToken(t) ? label(t) : 'le texte')" @click="remove(i)">×</button>
      </span>
      <span v-if="!modelValue.length" class="text-medium-emphasis text-body-medium px-1">Vide</span>
    </div>
    <div class="adders">
      <v-menu :close-on-content-click="true" max-height="320">
        <template #activator="{ props: p }">
          <v-btn v-bind="p" size="small" variant="tonal" :prepend-icon="mdiPlus" :disabled="!available.length">Attribut</v-btn>
        </template>
        <v-list density="compact">
          <v-list-item v-for="a in available" :key="a" :title="label(a)" @click="add(a)" />
        </v-list>
      </v-menu>
      <v-text-field
        v-model="text"
        density="compact"
        hide-details
        placeholder="Texte libre (espaces compris)"
        class="text-input"
        @keydown.enter.prevent="addText"
      >
        <template #append-inner>
          <v-btn size="x-small" variant="text" :disabled="!text" @click="addText">Ajouter</v-btn>
        </template>
      </v-text-field>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { mdiPlus } from '@mdi/js'

const props = defineProps({
  modelValue: { type: Array, default: () => [] },
  available: { type: Array, default: () => [] }, // jetons "{Nom}"
  colorOf: { type: Function, default: () => 'secondary' },
})
const emit = defineEmits(['update:modelValue'])

const text = ref('')
const dragFrom = ref(null)

const isToken = (t) => /^\{.+\}$/.test(t)
const label = (t) => t.slice(1, -1)
const visible = (t) => t.replace(/ /g, '·')

function update (arr) { emit('update:modelValue', arr) }
function remove (i) { const a = [...props.modelValue]; a.splice(i, 1); update(a) }
function add (t) { update([...props.modelValue, t]) }
function addText () {
  if (!text.value) return
  add(text.value)
  text.value = ''
}
function dropOn (i) {
  const from = dragFrom.value
  if (from === null || from === i) return
  const a = [...props.modelValue]
  const [moved] = a.splice(from, 1)
  a.splice(i, 0, moved)
  update(a)
  dragFrom.value = null
}
</script>

<style scoped>
.tokens {
  display: flex; flex-wrap: wrap; gap: 6px;
  padding: 10px;
  min-height: 48px;
  border-radius: 10px;
  background: rgb(var(--v-theme-surface-light));
}
.token {
  display: inline-flex; align-items: center; gap: 4px;
  padding: 3px 4px 3px 9px;
  border-radius: 7px;
  font-size: 0.85rem;
  line-height: 1.35;
  cursor: grab;
  user-select: none;
}
.token.is-attr {
  background: rgba(var(--tok), 0.16);
  color: rgb(var(--tok));
  font-weight: 600;
}
.token.is-text {
  border: thin dashed rgba(var(--v-theme-on-surface), 0.35);
  font-family: var(--sciz-mono);
  white-space: pre;
}
.token-x {
  border: 0; background: transparent; color: inherit; cursor: pointer;
  width: 18px; height: 18px; border-radius: 50%;
  font-size: 15px; line-height: 1; opacity: 0.6;
}
.token-x:hover { opacity: 1; background: rgba(var(--v-theme-on-surface), 0.1); }
.adders { display: flex; align-items: center; gap: 8px; margin-top: 8px; flex-wrap: wrap; }
.text-input { flex: 1 1 220px; max-width: 360px; }
</style>
