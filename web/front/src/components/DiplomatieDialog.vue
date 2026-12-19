<template>
  <v-dialog :model-value="modelValue" max-width="620" scrollable @update:model-value="$emit('update:modelValue', $event)">
    <v-card class="card-outlined">
      <v-card-title class="pt-4 d-flex align-center">Diplomatie de la coterie<v-spacer /><v-btn icon variant="text" size="small" aria-label="Fermer" @click="$emit('update:modelValue', false)"><v-icon :icon="mdiClose" /></v-btn></v-card-title>
      <v-card-text>
        <form v-if="admin" class="formulaire" @submit.prevent="enregistre">
          <v-btn-toggle v-model="f.statut" mandatory density="compact" variant="outlined" divided class="statuts">
            <v-btn v-for="(s, k) in STATUTS" :key="k" :value="k" size="small"><span class="rond" :style="{ background: s.color }" />{{ s.label }}</v-btn>
          </v-btn-toggle>
          <v-btn-toggle v-model="f.genre" mandatory density="compact" variant="outlined" divided class="statuts genres" @update:model-value="vide">
            <v-btn v-for="g in GENRES" :key="g.value" :value="g.value" size="small">{{ g.title }}</v-btn>
          </v-btn-toggle>
          <v-text-field v-if="f.genre === 'monstre'" v-model="f.cible" label="Numéro du monstre, ou plusieurs" density="compact" :hint="indice" persistent-hint :hide-details="!indice" />
          <v-combobox
            v-else v-model="choisi" v-model:search="q" :items="propositions" item-title="nom" item-value="cible" return-object no-filter clearable :loading="cherche"
            :label="f.genre === 'troll' ? 'Nom ou numéro du trõll, ou plusieurs numéros' : f.genre === 'guilde' ? 'Nom ou numéro de la guilde, ou plusieurs numéros' : 'Nom du monstre (bestiaire)'"
            :no-data-text="(q || '').trim().length < mini ? `Tapez au moins ${mini} lettres…` : cherche ? 'Recherche…' : 'Rien trouvé.'" density="compact"
            :hint="indice" persistent-hint :hide-details="!indice"
          >
            <template #item="{ props: p, item }"><v-list-item v-bind="p" :title="item.nom" :subtitle="f.genre === 'espece' ? undefined : 'n° ' + item.cible" /></template>
          </v-combobox>
          <v-text-field v-model="f.note" label="Note (facultative)" maxlength="500" density="compact" hide-details />
          <v-btn type="submit" color="primary" variant="flat" :loading="envoi" :disabled="!cible">Enregistrer</v-btn>
        </form>
        <div v-else class="text-body-medium text-medium-emphasis mb-3">Seuls les administrateurs de la coterie peuvent modifier cette liste.</div>

        <div v-if="!lignes.length" class="text-body-medium text-medium-emphasis mt-4">Personne n'est surveillé pour le moment.</div>
        <div v-else-if="admin" class="lot">
          <v-checkbox-btn :model-value="tous" :indeterminate="!!coches.length && !tous" density="compact" aria-label="Tout sélectionner" @update:model-value="coches = $event ? lignes.map((l) => l.id) : []" />
          <span class="text-body-small">{{ coches.length ? coches.length + ' sélectionné' + (coches.length > 1 ? 's' : '') : 'Tout sélectionner' }}</span>
          <template v-if="coches.length">
            <v-spacer />
            <v-btn v-for="(s, k) in STATUTS" :key="k" size="small" variant="outlined" :loading="lotEnCours === k" @click="enLot({ statut: k })"><span class="rond" :style="{ background: s.color }" />{{ s.label }}</v-btn>
            <v-btn size="small" variant="outlined" color="error" :prepend-icon="mdiDeleteOutline" :loading="lotEnCours === 'retire'" @click="enLot({ retire: true })">Retirer</v-btn>
          </template>
        </div>
        <div v-for="l in lignes" :key="l.id" class="ligne">
          <v-checkbox-btn v-if="admin" v-model="coches" :value="l.id" density="compact" :aria-label="'Sélectionner ' + l.nom" class="flex-grow-0" />
          <span class="rond" :style="{ background: STATUTS[l.statut].color }" />
          <div class="flex-grow-1 min-w-0">
            <div class="nom">{{ l.nom }}</div>
            <div class="sous">{{ STATUTS[l.statut].label }}, {{ GENRE[l.genre] }}<template v-if="l.genre !== 'espece'"> n° {{ l.cible }}</template><template v-if="l.auteur">, par {{ l.auteur }}</template></div>
            <div v-if="l.note" class="note">{{ l.note }}</div>
          </div>
          <template v-if="admin">
            <v-btn icon variant="text" size="small" :aria-label="'Modifier ' + l.nom" @click="remplit(l)"><v-icon :icon="mdiPencilOutline" /></v-btn>
            <v-btn icon variant="text" size="small" :aria-label="'Retirer ' + l.nom" :loading="retrait === l.id" @click="retire(l)"><v-icon :icon="mdiDeleteOutline" /></v-btn>
          </template>
        </div>
      </v-card-text>
    </v-card>
  </v-dialog>
</template>

<script setup>
// Liste des trõlls, guildes et monstres surveillés par la coterie ; les admins y ajoutent et retirent.
import { computed, reactive, ref, watch } from 'vue'
import { mdiClose, mdiDeleteOutline, mdiPencilOutline } from '@mdi/js'
import { STATUTS } from '../lib/carte'
import { deleteDiplomatie, lotDiplomatie, saveDiplomatie, searchDiplomatie, searchMobs } from '../lib/api'
import { notify } from '../lib/notify'

const props = defineProps({
  modelValue: Boolean,
  coterieId: { type: Number, required: true },
  lignes: { type: Array, required: true },
  admin: Boolean,
  depart: { type: Object, default: null }, // { genre, cible, nom } : formulaire déjà rempli
})
const emit = defineEmits(['update:modelValue', 'change'])

const GENRE = { troll: 'trõll', guilde: 'guilde', monstre: 'monstre', espece: 'type de monstre' }
const GENRES = [{ value: 'troll', title: 'Trõll' }, { value: 'guilde', title: 'Guilde' }, { value: 'monstre', title: 'Monstre' }, { value: 'espece', title: 'Type de monstre' }]
const f = reactive({ genre: 'troll', cible: '', statut: 'ennemi', note: '' })
const choisi = ref(null)
const q = ref('')
const propositions = ref([])
const cherche = ref(false)
const envoi = ref(false)
const retrait = ref(null)
const mini = computed(() => (f.genre === 'espece' ? 3 : 2))
// Plusieurs numéros séparés par n'importe quoi : « 104126, 95342 ; 12 ». Un numéro que SCIZ ne connaît pas est accepté.
// Le champ garde le texte tapé (choisi est alors une chaîne) ; un nom choisi dans la liste donne un objet.
const tape = computed(() => (f.genre === 'monstre' ? f.cible : f.genre !== 'espece' && typeof choisi.value === 'string' ? choisi.value : ''))
const numeros = computed(() => [...new Set(String(tape.value || '').match(/\d+/g) || [])].map((n) => String(Number(n))))
const indice = computed(() => (numeros.value.length > 1 ? numeros.value.length + ' numéros : ' + numeros.value.join(', ') : ''))
const cible = computed(() => (f.genre === 'monstre' || typeof choisi.value === 'string' ? numeros.value.join(' ') : choisi.value?.cible || ''))
const coches = ref([])
const tous = computed(() => props.lignes.length > 0 && coches.value.length === props.lignes.length)
const lotEnCours = ref(null)
watch(() => props.lignes, (l) => { const ids = new Set(l.map((x) => x.id)); coches.value = coches.value.filter((i) => ids.has(i)) })

function vide () { choisi.value = null; f.cible = ''; propositions.value = [] }
function remplit (l) {
  vide()
  Object.assign(f, { genre: l.genre, cible: String(l.cible), statut: l.statut || 'ennemi', note: l.note || '' })
  choisi.value = { cible: String(l.cible), nom: l.nom }
  propositions.value = [choisi.value]
}
watch(() => props.modelValue, (ouvert) => {
  if (!ouvert) return
  if (props.depart) remplit(props.lignes.find((l) => l.genre === props.depart.genre && l.cible === String(props.depart.cible)) || props.depart)
  else { vide(); f.note = '' }
}, { immediate: true })

let timer = null
let tour = 0
watch(q, (v) => {
  clearTimeout(timer)
  const moi = ++tour // une réponse en route pour l'ancienne saisie sera ignorée
  const s = (v || '').trim()
  cherche.value = false
  if (choisi.value && s === choisi.value.nom) return
  if (s.length < mini.value) { propositions.value = []; return }
  cherche.value = true
  timer = setTimeout(async () => {
    try {
      let l
      if (f.genre === 'espece') {
        const ages = (await searchMobs(s)).map((m) => m.nom)
        const noms = [...new Set(ages.map((n) => n.replace(/ \[[^\]]*\]$/, '')))]
        l = [...noms.map((n) => ({ cible: n, nom: n + ' (tous les âges)' })), ...ages.map((n) => ({ cible: n, nom: n }))].slice(0, 80)
      } else l = await searchDiplomatie(f.genre, s)
      if (moi === tour) propositions.value = l
    } catch (e) {
      if (moi === tour) notify.error(e.message)
    } finally {
      if (moi === tour) cherche.value = false
    }
  }, 300)
})

async function enregistre () {
  if (!cible.value) return
  envoi.value = true
  try {
    const envoyes = f.genre === 'espece' ? [] : cible.value.split(' ')
    const lignes = await saveDiplomatie(props.coterieId, { genre: f.genre, cible: cible.value, statut: f.statut, note: f.note })
    emit('change', lignes)
    const inconnus = lignes.filter((l) => l.genre === f.genre && envoyes.includes(l.cible) && l.nom === 'n° ' + l.cible).map((l) => l.cible)
    if (inconnus.length) notify.info('Ajouté' + (inconnus.length > 1 ? 's' : '') + ', mais inconnu' + (inconnus.length > 1 ? 's' : '') + ' de SCIZ : n° ' + inconnus.join(', '))
    else notify.success('Diplomatie mise à jour')
    vide(); f.note = ''
  } catch (e) {
    notify.error(e.message)
  } finally { envoi.value = false }
}
async function enLot (action) {
  lotEnCours.value = action.retire ? 'retire' : action.statut
  try {
    emit('change', await lotDiplomatie(props.coterieId, { ids: coches.value, ...action }))
    coches.value = []
  } catch (e) { notify.error(e.message) } finally { lotEnCours.value = null }
}
async function retire (l) {
  retrait.value = l.id
  try { emit('change', await deleteDiplomatie(props.coterieId, l.id)) } catch (e) { notify.error(e.message) } finally { retrait.value = null }
}
</script>

<style scoped>
.formulaire { display: grid; gap: 12px; margin-bottom: 14px; }
.statuts { justify-self: start; max-width: 100%; }
.genres .v-btn { padding: 0 5px; min-width: 0; letter-spacing: 0; }
.rond { display: inline-block; flex: 0 0 10px; width: 10px; height: 10px; margin-right: 6px; border-radius: 99px; }
.lot { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 6px 0; }
.ligne { display: flex; align-items: center; gap: 6px; padding: 8px 0; border-top: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.min-w-0 { min-width: 0; }
.nom { font-weight: 600; overflow-wrap: anywhere; }
.sous { font-size: 0.76rem; opacity: 0.7; }
.note { font-size: 0.84rem; overflow-wrap: anywhere; }
</style>
