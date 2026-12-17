<template>
  <div>
    <div class="formulaire">
      <label class="rang"><span class="quoi">Départ</span><input v-model="depart" class="champ" placeholder="X / Y / N" maxlength="20"><v-btn v-if="moi" size="x-small" variant="tonal" @click.prevent="depart = texte(moi)">Moi</v-btn></label>
      <label class="rang"><span class="quoi">Arrivée</span><input v-model="arrivee" class="champ" placeholder="X / Y / N" maxlength="20"><v-btn size="x-small" variant="tonal" class="inverse" aria-label="Inverser le départ et l'arrivée" :disabled="!depart && !arrivee" @click.prevent="inverse"><v-icon :icon="mdiSwapVertical" size="16" /><v-tooltip activator="parent">Inverser le départ et l'arrivée</v-tooltip></v-btn></label>
      <div class="rang">
        <label class="option"><input v-model="opts.de" type="checkbox"> DE</label>
        <label class="option"><input v-model="opts.tgv" type="checkbox"> T.G.V.</label>
        <input v-if="opts.tgv" v-model="opts.budget" type="number" min="0" class="champ budget" placeholder="max GG" aria-label="Budget maximum en GG">
        <v-btn v-if="depart || arrivee" icon size="x-small" density="compact" variant="text" class="ml-auto" aria-label="Effacer le trajet" @click="efface"><v-icon :icon="mdiClose" /><v-tooltip activator="parent">Effacer le trajet</v-tooltip></v-btn>
      </div>
      <div v-if="avis || (calcul && !resultats)" class="note" role="status">{{ avis || 'Calcul…' }}</div>
    </div>

    <div v-if="resultats && !resultats.length" class="text-body-medium text-medium-emphasis mt-3">Aucun chemin trouvé.</div>
    <div v-else-if="resultats" class="mt-3">
      <label v-for="(r, i) in resultats" :key="i" class="resultat" :class="{ choisi: i === choisi }">
        <input v-model="choisi" type="radio" name="trajet" :value="i">
        <b>{{ r.pa }} PA</b><span>{{ r.gg ? fmt(r.gg) + ' GG' : 'gratuit' }}</span>
        <span class="note">{{ resultats.length < 2 ? '' : i === 0 ? 'plus rapide' : i === resultats.length - 1 ? 'moins cher' : '' }}</span>
        <span v-if="i === choisi" class="aide" tabindex="0" role="img" :aria-label="AIDE" @click.prevent="aide = true" @blur="aide = false"><v-icon :icon="mdiInformationOutline" size="16" /><v-tooltip v-model="aide" activator="parent" :open-on-hover="souris" open-on-focus max-width="300" :text="AIDE" /></span>
      </label>
      <ol class="etapes">
        <li v-for="(e, i) in resultats[choisi].etapes" :key="i">
          <template v-if="e.type === 'marche'">{{ opts.de ? 'DE' : 'À pied' }} jusqu'à {{ QUOI[e.quoi] }} <b>{{ texte(e.a) }}</b></template>
          <template v-else>T.G.V. vers <b>{{ e.a.nom }}</b> ({{ e.a.id }}), {{ texte(e.a) }}</template>
          <span class="note"> {{ e.pa }} PA<template v-if="e.type === 'tgv'">, {{ e.gg ? fmt(e.gg) + ' GG' : 'gratuit' }}</template></span>
        </li>
      </ol>
    </div>
  </div>
</template>

<script setup>
// Calcul de trajet : le départ et l'arrivée sont des textes « X / Y / N », partagés avec l'adresse de la page.
import { onBeforeUnmount, ref, watch } from 'vue'
import { mdiClose, mdiInformationOutline, mdiSwapVertical } from '@mdi/js'
import { getCarteStations } from '../lib/api'
import { notify } from '../lib/notify'
import { trajets } from '../lib/trajet'

const props = defineProps({
  moi: { type: Object, default: null },
  terrain: { type: Function, required: true },
  pret: Boolean, // carte et lieux chargés : avant, on ne connaîtrait pas les trous
})
const depart = defineModel('depart', { type: String, required: true })
const arrivee = defineModel('arrivee', { type: String, required: true })
const emit = defineEmits(['trajet'])

const AIDE = 'PA au minimum : une case occupée que la coterie ne voit pas coûte 1 PA de plus au départ. Trous, puits, geysers et pièges connus sont évités. Les GG viennent des prix publics de MountyHall, sans les diplomaties de guilde, qui peuvent les changer.'
const QUOI = { arrivee: 'l\'arrivée', tgv: 'la station' }
const opts = defineModel('opts', { type: Object, required: true }) // { de, tgv, budget }
const resultats = ref(null)
const choisi = ref(0)
const calcul = ref(false)
const avis = ref('')
const aide = ref(false)
const souris = matchMedia('(hover: hover)').matches // au toucher, la fausse sortie de souris refermerait l'aide aussitôt
const fmt = (v) => v.toLocaleString('fr-FR')
const texte = (p) => `${p.x} / ${p.y} / ${p.n}`

// Position saisie, ou null tant qu'elle est incomplète
function lit (t, quoi) {
  const m = (t || '').match(/-?\d+/g)?.map(Number)
  if (m?.length !== 3) return null
  const [x, y, n] = m
  if (Math.abs(x) > 120 || Math.abs(y) > 120 || n > 0 || n < -125) throw new Error(`${quoi} : cette position est hors du Hall (N est négatif sous terre)`)
  return { x, y, n }
}

let stations = null
let tour = 0
async function calcule (cadre) {
  const moi = ++tour
  let a = null; let b = null
  avis.value = ''
  try { a = lit(depart.value, 'Départ'); b = lit(arrivee.value, 'Arrivée') } catch (e) { avis.value = e.message; a = null }
  if (!a || !b || !props.pret) { calcul.value = false; resultats.value = null; return montre(false) }
  calcul.value = true
  if (opts.value.tgv && !stations) {
    try {
      stations = (await getCarteStations()).map(([id, x, y, n, prix, facteur, nom]) => ({ id, x, y, n, prix, facteur, nom }))
    } catch (e) { notify.error('T.G.V. ignorés : ' + e.message) }
  }
  await new Promise((r) => setTimeout(r, 30)) // laisse « Calcul… » s'afficher
  if (moi !== tour) return // une saisie plus récente est partie entre-temps
  resultats.value = trajets(a, b, {
    de: opts.value.de, terrain: props.terrain(), stations: opts.value.tgv ? stations || [] : [], budget: opts.value.budget ? Number(opts.value.budget) : null,
  })
  choisi.value = 0
  calcul.value = false
  montre(cadre)
}
// À la volée, un instant après la dernière frappe. La carte se recadre si le départ ou l'arrivée a changé, pas pour une option
let attente
watch([depart, arrivee, () => props.pret, opts], ([d, a], [d0, a0]) => {
  clearTimeout(attente)
  attente = setTimeout(calcule, d0 === undefined ? 0 : 400, d0 !== undefined && (d !== d0 || a !== a0))
}, { deep: true, immediate: true })
onBeforeUnmount(() => { clearTimeout(attente); tour++ })
const montre = (cadre) => emit('trajet', resultats.value?.[choisi.value] || null, cadre)
watch(choisi, () => montre(false))
function inverse () { [depart.value, arrivee.value] = [arrivee.value, depart.value] }
function efface () { depart.value = ''; arrivee.value = ''; resultats.value = null; montre(false) }
</script>

<style scoped>
.formulaire { display: grid; grid-template-columns: minmax(0, 1fr); gap: 5px; }
.rang { display: flex; align-items: center; gap: 6px; font-size: 0.82rem; }
.quoi { flex: 0 0 46px; }
.rang > .champ { flex: 1 1 0; }
.rang > .budget { flex: 0 1 96px; padding-right: 2px; }
.option { display: flex; align-items: center; gap: 5px; white-space: nowrap; cursor: pointer; }
.option input, .resultat input { accent-color: rgb(var(--v-theme-primary)); }
.resultat { display: flex; align-items: center; gap: 8px; padding: 3px 6px; font-size: 0.82rem; border-radius: 7px; cursor: pointer; }
.resultat.choisi { background: rgba(var(--v-theme-primary), 0.1); }
.resultat .note { margin-left: auto; }
.resultat > * { white-space: nowrap; }
.aide { display: flex; cursor: help; }
.etapes { margin: 6px 0; padding-left: 18px; font-size: 0.8rem; }
.etapes li { padding: 2px 0; overflow-wrap: anywhere; }
.note { font-size: 0.75rem; opacity: 0.7; }
.etapes .note { margin-left: 6px; }
</style>
