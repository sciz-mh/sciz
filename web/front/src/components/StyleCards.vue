<template>
  <v-item-group :model-value="modelValue" mandatory class="styles-jeu" @update:model-value="(v) => v && emit('update:modelValue', v)">
    <v-item v-for="s in STYLES" :key="s.cle" v-slot="{ isSelected, toggle }" :value="s.cle">
      <v-card class="card-outlined style-jeu" :class="{ choisi: isSelected, vide: !styles[s.cle].joueurs }" :aria-pressed="isSelected" @click="toggle">
        <div class="tete">
          <img :src="image(s.icone)" alt="" class="icone">
          <div class="titres">
            <div class="font-weight-bold">{{ s.pluriel }}</div>
            <div class="text-body-small text-medium-emphasis">{{ nombre(styles[s.cle]) }}</div>
          </div>
        </div>
        <div class="total">{{ fmt(styles[s.cle].n) }}<span>{{ s.unite }}</span></div>
        <div class="pied text-body-small"><slot :style-jeu="s" :stat="styles[s.cle]" /></div>
      </v-card>
    </v-item>
  </v-item-group>
</template>

<script setup>
// Les styles de jeu, à choisir. styles : { clé: { n, joueurs, principal } }
import { image } from '../lib/images'
import { fmt } from '../lib/stats'
import { STYLES } from '../lib/styles'

defineProps({ styles: { type: Object, required: true }, modelValue: { type: String, required: true } })
const emit = defineEmits(['update:modelValue'])
const nombre = (x) => (x.joueurs ? `${fmt(x.principal)} spécialiste${x.principal > 1 ? 's' : ''}` : 'Personne')
</script>

<style scoped>
.styles-jeu { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 12px; }
.style-jeu { padding: 14px; display: flex; flex-direction: column; gap: 6px; transition: transform 0.15s, border-color 0.15s, background-color 0.15s; }
.style-jeu:hover { transform: translateY(-2px); }
.style-jeu.choisi { border: 2px solid rgb(var(--v-theme-primary)); padding: 13px; background: rgba(var(--v-theme-primary), 0.07); }
.style-jeu.vide { opacity: 0.55; }
.tete { display: flex; align-items: center; gap: 10px; }
.titres { min-width: 0; line-height: 1.25; }
.icone { width: 38px; height: 38px; object-fit: contain; flex: none; }
.total { font-size: 1.35rem; font-weight: 700; line-height: 1.2; }
.total span { margin-left: 5px; font-size: 0.8rem; font-weight: 400; color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity)); }
.pied { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-height: 1.4em; }
@media (max-width: 1100px) { .styles-jeu { grid-template-columns: repeat(auto-fill, minmax(165px, 1fr)); } }
@media (max-width: 600px) {
  .styles-jeu { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .style-jeu { padding: 10px; } .style-jeu.choisi { padding: 9px; }
  .icone { width: 30px; height: 30px; }
}
@media (prefers-reduced-motion: reduce) { .style-jeu { transition: none; } .style-jeu:hover { transform: none; } }
</style>
