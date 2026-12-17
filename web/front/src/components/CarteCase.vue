<template>
  <div class="case">
    <div class="d-flex align-center ga-1 mb-2">
      <v-btn v-if="element" icon variant="text" size="small" aria-label="Retour à la case" @click="element = null"><v-icon :icon="mdiArrowLeft" /></v-btn>
      <div class="titre flex-grow-1">{{ element ? fiche?.titre || element.nom : `Case ${choix.x} / ${choix.y}` }}</div>
      <v-btn icon variant="text" size="small" aria-label="Fermer" @click="$emit('fermer')"><v-icon :icon="mdiClose" /></v-btn>
    </div>

    <!-- Contenu de la case, de la surface vers le fond -->
    <template v-if="!element">
      <v-alert v-if="dangers" type="error" variant="tonal" density="compact" class="mb-3" :icon="mdiAlert">Case dangereuse : {{ dangers }}</v-alert>
      <div v-if="!els.length && !trous" class="text-body-medium text-medium-emphasis">Rien de connu ici avec les filtres choisis.</div>
      <button v-for="e in tries" :key="e.genre + e.id" type="button" class="element" @click="element = e">
        <span class="pastille" :style="{ background: CAT[e.cat].color }" />
        <span class="min-w-0 flex-grow-1">
          <span class="nom">{{ e.nom }}<template v-if="e.age"> [{{ e.age }}]</template><template v-if="e.tag"> {{ e.tag }}</template></span>
          <span class="sous">{{ sous(e) }}</span>
        </span>
        <span class="n">N {{ e.n }}</span>
      </button>
    </template>

    <!-- Fiche d'un élément -->
    <template v-else>
      <div class="text-body-small text-medium-emphasis mb-3">{{ element.x }} / {{ element.y }} / {{ element.n }}<template v-if="element.genre !== 'lieux' && element.genre !== 'pieges'">, vu {{ anciennete(element.vu) }}</template></div>
      <v-skeleton-loader v-if="chargement" type="list-item-two-line@3" class="bg-transparent" />
      <template v-else>
        <div v-if="erreur" class="text-body-medium text-medium-emphasis mb-3">{{ erreur }}</div>
        <div v-if="fiche?.blason" class="mb-3"><TrollAvatar :src="fiche.blason" :name="element.nom" :seed="element.id" :size="64" rounded="lg" fit="contain" /></div>
        <dl v-if="fiche?.lignes.length" class="lignes"><template v-for="[k, v] in fiche.lignes" :key="k"><dt>{{ k }}</dt><dd>{{ v }}</dd></template></dl>
        <div v-else-if="fiche" class="text-body-medium text-medium-emphasis mb-3">La coterie n'en sait pas plus.</div>
        <template v-if="events.length">
          <div class="section-title mt-4 mb-1">Derniers événements</div>
          <div v-for="e in events" :key="e.id" class="evenement"><time>{{ formatDateTime(e.time) }}</time>{{ e.title }}</div>
        </template>
        <div class="d-flex flex-wrap ga-2 mt-4">
          <v-btn v-if="events.length" size="small" variant="tonal" :to="{ path: '/voliere', query: { numero: element.id } }">Tous ses événements</v-btn>
          <v-btn v-if="fiche?.lien" size="small" variant="tonal" :href="fiche.lien" target="_blank" rel="noopener">MountyHall</v-btn>
        </div>
      </template>
    </template>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { mdiAlert, mdiArrowLeft, mdiClose } from '@mdi/js'
import TrollAvatar from './TrollAvatar.vue'
import { CAT, anciennete, resume } from '../lib/carte'
import { getCarteFiche, getEvents } from '../lib/api'
import { normalizeEvent } from '../lib/events'
import { formatDateTime } from '../lib/time'

const props = defineProps({
  coterieId: { type: Number, required: true },
  choix: { type: Object, required: true },
  els: { type: Array, required: true },
  trous: { type: Array, default: null },
})
defineEmits(['fermer'])

const element = ref(null)
const fiche = ref(null)
const events = ref([])
const chargement = ref(false)
const erreur = ref('')
watch(() => props.choix, (c) => { element.value = c.element || null }, { immediate: true })

const tries = computed(() => [...props.els].sort((a, b) => b.n - a.n || CAT[a.cat].rang - CAT[b.cat].rang))
const dangers = computed(() => [resume(props.els.filter((e) => CAT[e.cat].danger)), props.trous && `trou de météorite (N ${props.trous.join(', ')})`].filter(Boolean).join(', '))
const niveau = (e) => (e.niv == null ? '' : 'niveau ' + (Array.isArray(e.niv) ? (e.niv[0] === e.niv[1] ? e.niv[0] : `${e.niv[0]} à ${e.niv[1]}`) : e.niv))
const sous = (e) => [CAT[e.cat].label, e.race, niveau(e), e.guilde, e.vu ? 'vu ' + anciennete(e.vu) : ''].filter(Boolean).join(', ')

watch(element, async (e) => {
  fiche.value = null; events.value = []; erreur.value = ''
  if (!e) return
  chargement.value = true
  const [f, ev] = await Promise.allSettled([getCarteFiche(props.coterieId, e.genre, e.id), getEvents(props.coterieId, { limit: 5, numero: e.id })])
  if (element.value !== e) return // un autre élément a été ouvert entre-temps
  chargement.value = false
  if (f.status === 'fulfilled') fiche.value = f.value
  else erreur.value = f.reason.message
  if (ev.status === 'fulfilled') events.value = (ev.value.events || []).map(normalizeEvent)
}, { immediate: true })
</script>

<style scoped>
.titre { font-weight: 700; font-size: 1.02rem; overflow-wrap: anywhere; }
.element { display: flex; align-items: center; gap: 10px; width: 100%; padding: 8px 6px; text-align: left; border: 0; border-radius: 10px; background: none; color: inherit; }
.element:hover, .element:focus-visible { background: rgba(var(--v-theme-on-surface), 0.06); }
.pastille { flex: 0 0 10px; height: 10px; border-radius: 99px; }
.nom { display: block; font-weight: 600; font-size: 0.9rem; overflow-wrap: anywhere; }
.sous { display: block; font-size: 0.76rem; opacity: 0.7; }
.n { font-size: 0.8rem; font-weight: 600; white-space: nowrap; }
.min-w-0 { min-width: 0; }
.lignes { display: grid; grid-template-columns: auto 1fr; gap: 4px 14px; font-size: 0.86rem; }
.lignes dt { opacity: 0.65; }
.lignes dd { font-weight: 600; overflow-wrap: anywhere; }
.evenement { font-size: 0.82rem; padding: 5px 0; border-top: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); overflow-wrap: anywhere; }
.evenement time { display: block; font-size: 0.74rem; opacity: 0.65; }
</style>
