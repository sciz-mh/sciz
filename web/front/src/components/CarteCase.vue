<template>
  <div class="case">
    <!-- En-tête fixe : titre et boutons. Sur ordinateur, on déplace la fenêtre en le tirant -->
    <div class="tete">
      <div class="d-flex align-center ga-1">
        <v-btn v-if="element" icon variant="text" size="x-small" aria-label="Retour à la case" @click="element = null"><v-icon :icon="mdiArrowLeft" /></v-btn>
        <TrollAvatar v-if="element && fiche?.blason" :src="fiche.blason" :name="element.nom" :seed="element.id" :size="32" rounded="md" fit="contain" />
        <div class="titre flex-grow-1">{{ element ? fiche?.titre || element.nom : choix.recherche ? `${choix.total || 'Aucun'} résultat${choix.total > 1 ? 's' : ''} : ${choix.recherche}` : choix.cases ? `${els.length} éléments` : `Case ${choix.x} / ${choix.y}` }}</div>
        <v-btn icon variant="text" size="x-small" aria-label="Fermer" @click="$emit('fermer')"><v-icon :icon="mdiClose" /></v-btn>
      </div>
      <div v-if="element" class="sous">{{ element.x }} / {{ element.y }} / {{ element.n }}<template v-if="element.genre !== 'lieux' && element.genre !== 'pieges'">, vu {{ fiche?.vu ? `le ${formatDateTime(fiche.vu.quand + 'Z')}${fiche.vu.par ? ' par ' + fiche.vu.par : ''}` : depuis(element) }}</template></div>
      <div v-if="element?.fantome" class="fantome"><v-icon :icon="mdiGhost" size="15" /> Plus visible : une vue plus récente ne le montre plus ici. Il est parti, ou caché.</div>
      <div v-if="choix.recherche && !element" class="sous">{{ !choix.total ? 'Rien de ce nom ou de ce numéro parmi ce qui est connu sur la période choisie.' : choix.total > els.length ? `Les ${els.length} plus proches. Cliquez pour y aller.` : 'Cliquez pour y aller.' }}</div>
      <div v-else class="boutons">
        <v-btn v-if="retour" size="x-small" variant="tonal" @click="$emit('resultats')">Résultats</v-btn>
        <v-btn v-if="!element && choix.cases" size="x-small" variant="tonal" @click="$emit('zoom')">Zoomer ici</v-btn>
        <template v-else>
        <label v-if="!element" class="sous">N <input v-model.number="n" type="number" min="-125" max="0" class="champ-n" aria-label="Profondeur pour le trajet"></label>
        <v-btn size="x-small" variant="tonal" @click="$emit('trajet', 'depart', element || { ...choix, n })">Partir d'ici</v-btn>
        <v-btn size="x-small" variant="tonal" @click="$emit('trajet', 'arrivee', element || { ...choix, n })">Aller ici</v-btn>
        </template>
        <template v-if="element">
          <v-btn v-if="chassable(element)" size="x-small" variant="tonal" @click="$emit('chasser', proie(element))">Écho de chasse</v-btn>
          <v-btn v-for="m in marquables" :key="m.genre" size="x-small" variant="tonal" @click="$emit('marquer', m)">{{ m.label }}</v-btn>
          <v-btn v-if="fiche?.lien" size="x-small" variant="tonal" :href="fiche.lien" target="_blank" rel="noopener">MountyHall</v-btn>
          <v-btn v-if="events.length" size="x-small" variant="tonal" :to="{ path: '/voliere', query: { numero: element.id } }">Événements</v-btn>
        </template>
      </div>
    </div>

    <!-- Contenu de la case, de la surface vers le fond -->
    <div v-if="!element" class="corps">
      <div v-if="dangers && !choix.recherche" class="danger"><v-icon :icon="mdiAlert" size="14" /> Case dangereuse : {{ dangers }}</div>
      <div v-if="!els.length && !trous && !choix.recherche" class="sous">Rien de connu ici avec les filtres choisis.</div>
      <details v-for="sec in sections" :key="sec.key" class="section" :open="!replies.has(sec.key)" @toggle="replies[$event.target.open ? 'delete' : 'add'](sec.key)">
        <summary>{{ sec.label }} <span class="sous">{{ sec.els.length }}</span></summary>
        <div v-for="e in sec.els" :key="e.genre + e.id" class="rangee">
        <button type="button" class="element" @click="choix.recherche ? $emit('montrer', e) : element = e">
          <v-icon v-if="e.fantome" :icon="mdiGhost" size="14" :color="couleurDe(e)" class="spectre" title="Plus visible" /><span v-else class="pastille" :style="{ background: couleurDe(e) }" :title="CAT[e.cat].un" />
          <span class="min-w-0 flex-grow-1">
            <b>{{ e.nom }}<template v-if="e.age"> [{{ e.age }}]</template><template v-if="e.tag"> {{ e.tag }}</template></b><b v-if="diplo(e)" :style="{ color: STATUTS[diplo(e).statut].color }"> {{ STATUTS[diplo(e).statut].label }}</b>
            <span class="sous"> {{ sous(e) }}</span>
          </span>
          <span class="n">{{ choix.cases ? `${e.x} / ${e.y} / ${e.n}` : `N ${e.n}` }}</span>
        </button>
        <button v-if="chassable(e)" type="button" class="copie" title="Lancer un écho de chasse" :aria-label="'Lancer un écho de chasse : ' + complet(e)" @click="$emit('chasser', proie(e))"><v-icon :icon="mdiTarget" size="13" /></button>
        <button type="button" class="copie" title="Copier le nom complet" :aria-label="'Copier ' + complet(e)" @click="copyText(complet(e), 'Copié : ' + complet(e))"><v-icon :icon="mdiContentCopy" size="11" /></button>
        </div>
      </details>
    </div>

    <!-- Fiche d'un élément -->
    <div v-else class="corps">
      <div v-if="diplo(element)" class="diplo" :style="{ borderColor: STATUTS[diplo(element).statut].color }">
        <b>{{ STATUTS[diplo(element).statut].label }}</b><template v-if="['guilde', 'espece', 'sortes'].includes(diplo(element).genre)"> ({{ diplo(element).nom }})</template><template v-if="diplo(element).note"> : {{ diplo(element).note }}</template>
      </div>
      <v-skeleton-loader v-if="chargement" type="text@4" class="bg-transparent" />
      <template v-else>
        <div v-if="erreur" class="sous">{{ erreur }}</div>
        <!-- Deux caractéristiques courtes par ligne, les longues sur toute la largeur -->
        <dl v-if="fiche?.lignes.length" class="lignes"><div v-for="([k, v], i) in fiche.lignes" :key="k + i" :class="{ longue: k.length + v.length > 17 }"><dt>{{ k }}</dt><dd><a v-if="position(k, v)" href="#" class="lien" @click.prevent="$emit('aller', position(k, v))">{{ v }}</a><template v-else>{{ v }}</template></dd></div></dl>
        <div v-else-if="fiche" class="sous">{{ commune ? 'Rien de plus n\'est connu de tous.' : 'La coterie n\'en sait pas plus.' }}</div>
        <template v-if="events.length">
          <div class="section-title mt-2">Derniers événements</div>
          <div v-for="e in events" :key="e.id" class="evenement"><time class="sous">{{ formatDateTime(e.time).replace(/\/\d{4} (\d+:\d+):\d+/, ' $1') }}</time> {{ e.title }}</div>
        </template>
      </template>
    </div>
  </div>
</template>

<script>
import { reactive } from 'vue'

// Sections de la case, par genre d'élément. Celles qu'on replie le restent d'une case à l'autre
const SECTIONS = [['trolls', 'Trõlls'], ['monstres', 'Monstres'], ['tresors', 'Trésors'], ['champignons', 'Champignons'], ['lieux', 'Lieux']]
const replies = reactive(new Set())
</script>

<script setup>
import { apercu } from '../lib/session'
import { computed, ref, watch } from 'vue'
import { mdiAlert, mdiArrowLeft, mdiClose, mdiContentCopy, mdiGhost, mdiTarget } from '@mdi/js'
import TrollAvatar from './TrollAvatar.vue'
import { CAT, STATUTS, anciennete, couleurDe, niveau, resume, vuParLe } from '../lib/carte'
import { getCarteFiche, getEvents } from '../lib/api'
import { COMMUNE } from '../lib/coteries'
import { normalizeEvent } from '../lib/events'
import { copyText } from '../lib/notify'
import { formatDateTime } from '../lib/time'

const props = defineProps({
  coterieId: { type: Number, required: true },
  choix: { type: Object, required: true },
  els: { type: Array, required: true },
  trous: { type: Number, default: null }, // fond du puits de météorite de la case
  diplo: { type: Function, required: true }, // élément -> ligne de diplomatie ou null
  admin: Boolean,
  chasse: Boolean, // peut lancer un écho de chasse
  heure: { type: String, required: true }, // du chargement de la carte
  retour: Boolean, // on vient d'une liste de résultats
  fond: { type: Number, default: 0 }, // profondeur proposée pour un trajet depuis une case vide
})
defineEmits(['fermer', 'marquer', 'trajet', 'zoom', 'aller', 'montrer', 'resultats', 'chasser'])
// « Destination » et « Origine » d'un portail : on va voir l'autre bout
const position = (k, v) => { const m = (k === 'Destination' || k === 'Origine') && v.match(/^(-?\d+) \/ (-?\d+) \/ (-?\d+)$/); return m ? { x: +m[1], y: +m[2], n: +m[3] } : null }

const commune = computed(() => props.coterieId === COMMUNE.id)
const depuis = (e) => (commune.value && e.vu < 1440 ? 'il y a moins de 24 h' : commune.value ? anciennete(e.vu) : vuParLe(props.heure, e)) // la carte communautaire ne dit que le jour
const complet = (e) => `${e.nom}${e.age ? ` [${e.age}]` : ''}${e.tag ? ' ' + e.tag : ''} (${e.id})`
const chassable = (e) => props.chasse && (e.genre === 'monstres' || (e.genre === 'trolls' && !e.membre))
const proie = (e) => ({ id: e.id, nom: e.nom + (e.age ? ` [${e.age}]` : '') })
const element = ref(null)
const n = ref(props.fond)
const fiche = ref(null)
const events = ref([])
const chargement = ref(false)
const erreur = ref('')
watch(() => props.choix, (c) => { element.value = c.element || null; n.value = props.els[0]?.n ?? props.fond }, { immediate: true })

// Ce qu'un admin peut inscrire dans la diplomatie depuis cette fiche
const marquables = computed(() => {
  const e = element.value
  if (!props.admin || !e) return []
  if (e.genre === 'trolls') return [{ genre: 'troll', cible: e.id, nom: e.nom, label: 'Marquer' }, ...(e.guilde_id ? [{ genre: 'guilde', cible: e.guilde_id, nom: e.guilde, label: 'Marquer sa guilde' }] : [])]
  if (e.genre === 'monstres') return [{ genre: 'monstre', cible: e.id, nom: e.nom, label: 'Marquer' }, { genre: 'espece', cible: e.nom, nom: e.nom + ' (tous les âges)', label: 'Marquer ce type' }]
  return []
})
// Tas : d'abord la diplomatie, puis par catégorie
const tries = computed(() => props.choix.recherche ? props.els : props.choix.cases // résultats : déjà du plus proche au plus loin
  ? props.els.map((e) => [e, props.diplo(e) ? STATUTS[props.diplo(e).statut].rang : 99]).sort(([a, p], [b, q]) => p - q || CAT[a.cat].rang - CAT[b.cat].rang || b.n - a.n).map(([e]) => e)
  : [...props.els].sort((a, b) => b.n - a.n || CAT[a.cat].rang - CAT[b.cat].rang))
const sections = computed(() => SECTIONS.map(([key, label]) => ({ key, label, els: tries.value.filter((e) => (e.genre === 'pieges' ? 'lieux' : e.genre) === key) })).filter((sec) => sec.els.length))
const dangers = computed(() => [resume(props.els.filter((e) => CAT[e.cat].danger)), props.trous && `trou de météorite (jusqu'à N ${props.trous})`].filter(Boolean).join(', '))
const sous = (e) => [e.fantome ? 'plus visible, vu ici ' + depuis(e) : '', e.genre === 'trolls' ? (e.membre ? 'membre de la coterie' : 'trõll') : '', e.race, niveau(e), e.guilde, !e.fantome && !['lieux', 'pieges'].includes(e.genre) ? 'vu ' + depuis(e) : ''].filter(Boolean).join(', ')

watch(element, async (e) => {
  fiche.value = null; events.value = []; erreur.value = ''
  if (!e) return
  chargement.value = true
  const [f, ev] = await Promise.allSettled([getCarteFiche(props.coterieId, e.genre, e.id), commune.value || apercu ? { events: [] } : getEvents(props.coterieId, { limit: 5, numero: e.id })])
  if (element.value !== e) return // un autre élément a été ouvert entre-temps
  chargement.value = false
  if (f.status === 'fulfilled') fiche.value = f.value
  else erreur.value = f.reason.message
  if (ev.status === 'fulfilled') events.value = (ev.value.events || []).map(normalizeEvent)
}, { immediate: true })
</script>

<style scoped>
.case { display: flex; flex-direction: column; min-height: 0; font-size: 0.8rem; line-height: 1.3; }
.tete { flex: none; padding: 6px 8px; border-bottom: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.titre { font-weight: 700; font-size: 0.88rem; overflow-wrap: anywhere; }
.boutons { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; margin-top: 4px; }
.boutons :deep(.v-btn) { padding-inline: 7px; }
.corps { min-height: 0; padding: 4px 8px 6px; overflow-y: auto; }
.section summary { position: sticky; top: -4px; z-index: 1; padding: 3px 2px; font-size: 0.74rem; font-weight: 700; cursor: pointer; background: rgb(var(--v-theme-surface)); }
.section + .section { border-top: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.element { box-sizing: border-box; display: flex; align-items: baseline; gap: 6px; width: 100%; padding: 2px; text-align: left; border: 0; border-radius: 5px; background: none; color: inherit; overflow-wrap: anywhere; }
.rangee { display: flex; align-items: center; }
.copie { flex: none; padding: 3px; line-height: 0; border: 0; border-radius: 4px; background: none; color: inherit; opacity: 0.55; }
.copie:hover, .copie:focus-visible { opacity: 1; background: rgba(var(--v-theme-on-surface), 0.1); }
.element:hover, .element:focus-visible { background: rgba(var(--v-theme-on-surface), 0.06); }
.element b { font-weight: 600; }
.element b + b, .element b + .sous { margin-left: 5px; }
.pastille { flex: 0 0 8px; height: 8px; border-radius: 99px; }
.sous { font-size: 0.72rem; opacity: 0.7; }
.n { font-size: 0.72rem; font-weight: 600; white-space: nowrap; }
.champ-n { width: 50px; height: 20px; padding: 0 2px 0 5px; color: inherit; background: transparent; border: thin solid rgba(var(--v-border-color), 0.4); border-radius: 5px; }
.danger { margin-bottom: 3px; font-weight: 600; color: rgb(var(--v-theme-error)); }
.diplo { margin-bottom: 4px; padding: 2px 6px; border-left: 3px solid; border-radius: 3px; background: rgba(var(--v-theme-on-surface), 0.05); overflow-wrap: anywhere; }
.fantome { margin-top: 3px; font-size: 0.74rem; font-weight: 600; }
.spectre { flex: none; align-self: center; margin-inline: -3px; }
.min-w-0 { min-width: 0; }
.lignes { margin: 0; display: grid; grid-template-columns: 1fr 1fr; grid-auto-flow: dense; column-gap: 14px; font-size: 0.78rem; }
.lignes > div { display: flex; justify-content: space-between; gap: 8px; padding: 2px 0; border-bottom: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.lignes .longue { grid-column: 1 / -1; }
.lignes dt { flex: none; opacity: 0.65; }
.lignes dd { margin: 0; font-weight: 600; text-align: right; overflow-wrap: anywhere; }
.lignes .lien { color: rgb(var(--v-theme-primary)); }
.evenement { padding: 2px 0; font-size: 0.76rem; border-top: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); overflow-wrap: anywhere; }
</style>
