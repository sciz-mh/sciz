<template>
  <div>
    <form class="d-flex flex-column ga-2" @submit.prevent="calcule">
      <v-text-field v-model="depart" label="Départ" placeholder="X / Y / N" hide-details density="compact" maxlength="20">
        <template v-if="moi" #append-inner><v-btn size="x-small" variant="tonal" @click="depart = texte(moi)">Mon trõll</v-btn></template>
      </v-text-field>
      <v-text-field v-model="arrivee" label="Arrivée" placeholder="X / Y / N" hide-details density="compact" maxlength="20" />
      <label class="option"><input v-model="opts.de" type="checkbox"> Avec Déplacement Éclair</label>
      <label class="option"><input v-model="opts.portails" type="checkbox"> Portails de la coterie ({{ portails.length }})</label>
      <label class="option"><input v-model="opts.tgv" type="checkbox"> T.G.V.</label>
      <v-text-field v-if="opts.tgv" v-model="budget" type="number" min="0" label="Budget maximum (GG)" hide-details density="compact" clearable />
      <div class="d-flex ga-2">
        <v-btn type="submit" color="primary" variant="flat" size="small" :loading="calcul" class="flex-grow-1">Calculer</v-btn>
        <v-btn v-if="resultats || depart || arrivee" size="small" variant="tonal" @click="efface">Effacer</v-btn>
      </div>
    </form>

    <div v-if="resultats && !resultats.length" class="text-body-medium text-medium-emphasis mt-3">Aucun chemin trouvé.</div>
    <div v-else-if="resultats" class="mt-3">
      <label v-for="(r, i) in resultats" :key="i" class="resultat" :class="{ choisi: i === choisi }">
        <input v-model="choisi" type="radio" name="trajet" :value="i">
        <b>{{ r.pa }} PA</b><span>{{ r.gg ? fmt(r.gg) + ' GG' : 'gratuit' }}</span>
        <span v-if="resultats.length > 1" class="note">{{ i === 0 ? 'le plus rapide' : i === resultats.length - 1 ? 'le moins cher' : '' }}</span>
      </label>
      <ol class="etapes">
        <li v-for="(e, i) in resultats[choisi].etapes" :key="i">
          <template v-if="e.type === 'marche'">{{ opts.de ? 'Déplacement Éclair' : 'À pied' }} jusqu'à {{ QUOI[e.quoi] }} <b>{{ texte(e.a) }}</b></template>
          <template v-else-if="e.type === 'tgv'">T.G.V. vers <b>{{ e.a.nom }}</b> ({{ e.a.id }}), {{ texte(e.a) }}</template>
          <template v-else>Portail vers <b>{{ texte(e.a) }}</b></template>
          <span class="note"> {{ e.pa }} PA<template v-if="e.type === 'tgv'">, {{ e.gg ? fmt(e.gg) + ' GG' : 'gratuit' }}</template></span>
        </li>
      </ol>
      <div class="note">
        PA au minimum : une case occupée que la coterie ne voit pas coûte 1 PA de plus au départ. Trous, puits, geysers et pièges connus sont évités.
        <template v-if="resultats.some((r) => r.gg)"> Les GG viennent des prix publics de MountyHall, sans les diplomaties de guilde, qui peuvent les changer.</template>
        <template v-if="resultats[choisi].etapes.some((e) => e.type === 'portail')"> Un portail fait arriver à quelques cases près et peut avoir disparu.</template>
      </div>
    </div>
  </div>
</template>

<script setup>
// Calcul de trajet : le départ et l'arrivée sont des textes « X / Y / N », partagés avec l'adresse de la page.
import { nextTick, ref, watch } from 'vue'
import { getCarteStations } from '../lib/api'
import { notify } from '../lib/notify'
import { prefs } from '../lib/prefs'
import { trajets } from '../lib/trajet'

const props = defineProps({
  moi: { type: Object, default: null },
  portails: { type: Array, required: true }, // [{ x, y, n, xd, yd, nd }]
  terrain: { type: Function, required: true },
})
const depart = defineModel('depart', { type: String, required: true })
const arrivee = defineModel('arrivee', { type: String, required: true })
const emit = defineEmits(['trajet'])

const QUOI = { arrivee: 'l\'arrivée', tgv: 'la station', portail: 'le portail' }
const opts = prefs.trajet
const budget = ref('')
const resultats = ref(null)
const choisi = ref(0)
const calcul = ref(false)
const fmt = (v) => v.toLocaleString('fr-FR')
const texte = (p) => `${p.x} / ${p.y} / ${p.n}`

function lit (t, quoi) {
  const m = (t || '').match(/-?\d+/g)?.map(Number)
  if (m?.length !== 3) throw new Error(`${quoi} : écrivez X / Y / N, par exemple 12 / -34 / -56`)
  const [x, y, n] = m
  if (Math.abs(x) > 120 || Math.abs(y) > 120 || n > 0 || n < -125) throw new Error(`${quoi} : cette position est hors du Hall (N est négatif sous terre)`)
  return { x, y, n }
}

let stations = null
async function calcule () {
  let a, b
  try { a = lit(depart.value, 'Départ'); b = lit(arrivee.value, 'Arrivée') } catch (e) { return notify.error(e.message) }
  calcul.value = true
  try {
    if (opts.tgv && !stations) {
      try {
        stations = (await getCarteStations()).map(([id, x, y, n, prix, facteur, nom]) => ({ id, x, y, n, prix, facteur, nom }))
      } catch (e) { notify.error('T.G.V. ignorés : ' + e.message) }
    }
    await nextTick(); await new Promise((r) => setTimeout(r, 30)) // laisse le bouton montrer qu'il travaille
    const max = budget.value === '' || budget.value === null ? null : Number(budget.value)
    resultats.value = trajets(a, b, {
      de: opts.de, terrain: props.terrain(), stations: opts.tgv ? stations || [] : [], budget: max,
      portails: opts.portails ? props.portails.map((p) => ({ entree: { x: p.x, y: p.y, n: p.n }, sortie: { x: p.xd, y: p.yd, n: p.nd } })) : [],
    })
    choisi.value = 0
    montre(true)
  } finally { calcul.value = false }
}
const montre = (cadre) => emit('trajet', resultats.value?.[choisi.value] || null, cadre)
watch(choisi, () => montre(false))
function efface () { depart.value = ''; arrivee.value = ''; resultats.value = null; montre(false) }
defineExpose({ calcule })
</script>

<style scoped>
.option { display: flex; align-items: center; gap: 8px; font-size: 0.86rem; cursor: pointer; }
.option input, .resultat input { accent-color: rgb(var(--v-theme-primary)); }
.resultat { display: flex; align-items: center; gap: 8px; padding: 5px 8px; font-size: 0.88rem; border-radius: 8px; cursor: pointer; }
.resultat.choisi { background: rgba(var(--v-theme-primary), 0.1); }
.resultat .note { margin-left: auto; }
.etapes { margin: 10px 0 8px; padding-left: 20px; font-size: 0.84rem; }
.etapes li { padding: 3px 0; overflow-wrap: anywhere; }
.note { font-size: 0.75rem; opacity: 0.7; }
.etapes .note { margin-left: 6px; }
</style>
