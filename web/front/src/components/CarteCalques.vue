<template>
  <v-card class="card-outlined calques">
    <div class="tete">
      <span class="section-title flex-grow-1">Calques</span>
      <v-btn icon size="x-small" density="compact" variant="text" :disabled="!annulable" aria-label="Annuler" title="Annuler (Ctrl + Z)" @click="emit('annuler')"><v-icon :icon="mdiUndo" /></v-btn>
      <v-btn icon size="x-small" density="compact" variant="text" :disabled="!retablissable" aria-label="Rétablir" title="Rétablir (Ctrl + Y)" @click="emit('retablir')"><v-icon :icon="mdiRedo" /></v-btn>
      <v-btn icon size="x-small" density="compact" variant="text" :disabled="!annotations.length" aria-label="Effacer les annotations" title="Effacer toutes les annotations" @click="emit('effacer')"><v-icon :icon="mdiEraser" /></v-btn>
      <v-btn v-if="annotations.length" size="x-small" variant="text" @click="emit('masquer', null)">{{ annotations.some((z) => !z.cache) ? 'Tout masquer' : 'Tout afficher' }}</v-btn>
      <v-btn icon size="x-small" density="compact" variant="text" aria-label="Fermer les calques" @click="emit('fermer')"><v-icon :icon="mdiClose" /></v-btn>
    </div>
    <!-- Le premier de la liste est devant : l'inverse de l'ordre du dessin -->
    <ol ref="liste">
      <li v-for="{ z, i } in rangs" :key="i" :class="{ choisi: i === choisie, cache: z.cache }" draggable="true"
          @dragstart="tire = i; $event.dataTransfer.effectAllowed = 'move'" @dragend="tire = null" @dragover="survole($event, i)" @drop.prevent>
        <v-icon :icon="mdiDragVertical" size="16" class="prise" />
        <span v-if="z.carte" class="nom" :title="nom(z)"><v-icon :icon="mdiGrid" size="16" /><span>{{ nom(z) }}</span></span>
        <button v-else type="button" class="nom" :aria-pressed="i === choisie" :title="'Sélectionner : ' + nom(z)" @click="emit('choisir', i)">
          <v-icon :icon="z.fleche ? mdiArrowRight : z.rond ? mdiCircle : z.pts ? mdiVectorPolygon : mdiSquare" size="16" :color="z.couleur || COULEUR" /><span>{{ nom(z) }}</span>
        </button>
        <v-btn icon size="x-small" density="compact" variant="text" :disabled="i === zones.length - 1" :aria-label="`Mettre devant : ${nom(z)}`" title="Mettre devant" @click="range(i, i + 1, 0)"><v-icon :icon="mdiChevronUp" /></v-btn>
        <v-btn icon size="x-small" density="compact" variant="text" :disabled="i === 0" :aria-label="`Mettre derrière : ${nom(z)}`" title="Mettre derrière" @click="range(i, i - 1, 1)"><v-icon :icon="mdiChevronDown" /></v-btn>
        <v-btn icon size="x-small" density="compact" variant="text" :aria-label="`${z.cache ? 'Afficher' : 'Masquer'} : ${nom(z)}`" :title="z.cache ? 'Afficher' : 'Masquer'" @click="emit('masquer', i)"><v-icon :icon="z.cache ? mdiEyeOffOutline : mdiEyeOutline" /></v-btn>
        <span v-if="z.carte" class="place" />
        <v-btn v-else icon size="x-small" density="compact" variant="text" color="error" :aria-label="`Supprimer : ${nom(z)}`" title="Supprimer" @click="emit('supprimer', i)"><v-icon :icon="mdiDeleteOutline" /></v-btn>
      </li>
    </ol>
  </v-card>
</template>

<script setup>
// Liste des calques de la carte (les annotations, et le quadrillage avec ses entités), du plus en avant au plus en arrière
import { computed, nextTick, ref } from 'vue'
import { mdiArrowRight, mdiChevronDown, mdiChevronUp, mdiCircle, mdiClose, mdiDeleteOutline, mdiDragVertical, mdiEraser, mdiEyeOffOutline, mdiEyeOutline, mdiGrid, mdiRedo, mdiSquare, mdiUndo, mdiVectorPolygon } from '@mdi/js'
import { COULEUR } from '../lib/zones'

const props = defineProps({ zones: { type: Array, required: true }, choisie: { type: Number, default: null }, annulable: Boolean, retablissable: Boolean })
const emit = defineEmits(['choisir', 'masquer', 'ranger', 'supprimer', 'annuler', 'retablir', 'effacer', 'fermer'])
const rangs = computed(() => props.zones.map((z, i) => ({ z, i })).reverse())
const annotations = computed(() => props.zones.filter((z) => !z.carte))
const nom = (z) => z.carte ? 'Grille et entités' : z.texte?.trim() || (z.fleche ? (z.fleche === 4 ? 'Trait' : 'Flèche') : z.rond ? 'Cercle' : 'Zone')
const liste = ref(null)
let tire = null // rang de la ligne qu'on fait glisser
function survole (e, i) {
  if (tire === null) return
  e.preventDefault()
  if (tire !== i) { emit('ranger', tire, i); tire = i }
}
// Le clavier garde la main sur l'annotation déplacée
function range (de, vers, bouton) {
  emit('ranger', de, vers)
  nextTick(() => { const b = liste.value.children[props.zones.length - 1 - vers].querySelectorAll('.v-btn'); (b[bouton].disabled ? b[1 - bouton] : b[bouton]).focus({ preventScroll: true }) })
}
</script>

<style scoped>
.calques { position: absolute; top: 30px; left: 40px; z-index: 2; width: 280px; max-height: calc(100% - 70px); display: flex; flex-direction: column; padding: 6px 8px; }
.tete { display: flex; align-items: center; gap: 4px; cursor: move; touch-action: none; user-select: none; }
.place { flex: 0 0 26px; }
ol { list-style: none; margin: 0; padding: 0; overflow-y: auto; }
li { display: flex; align-items: center; border-radius: 6px; font-size: 0.82rem; }
li:hover { background: rgba(var(--v-theme-on-surface), 0.06); }
li.choisi { background: rgba(var(--v-theme-primary), 0.16); }
li.cache .nom { opacity: 0.5; }
li .v-btn, .tete .v-btn--icon { width: 26px; height: 26px; }
.prise { cursor: grab; opacity: 0.5; }
.nom { flex: 1; min-width: 0; display: flex; align-items: center; gap: 6px; padding: 5px 2px; text-align: left; color: inherit; background: none; border: 0; cursor: pointer; }
span.nom { cursor: grab; }
.nom span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
@media (pointer: coarse) { .prise { display: none; } }
</style>
