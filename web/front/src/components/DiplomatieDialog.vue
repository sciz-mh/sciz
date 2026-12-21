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
          <v-combobox
            v-model="choisi" v-model:search="q" :items="propositions" item-title="nom" item-value="cle" return-object no-filter clearable :loading="cherche"
            :label="f.genre === 'troll' ? 'Nom ou numéro du trõll, ou plusieurs numéros' : f.genre === 'guilde' ? 'Nom ou numéro de la guilde, ou plusieurs numéros' : f.genre === 'monstre' ? 'Nom ou numéro du monstre, ou plusieurs numéros' : 'Nom du monstre (bestiaire)'"
            :no-data-text="(q || '').trim().length < mini ? `Tapez au moins ${mini} lettres…` : cherche ? 'Recherche…' : 'Rien trouvé.'" density="compact"
            :hint="indice" persistent-hint :hide-details="!indice"
          >
            <template #item="{ props: p, item }"><v-list-item v-bind="p" :title="item.nom" :subtitle="f.genre === 'espece' ? undefined : 'n° ' + item.cible" /></template>
          </v-combobox>
          <v-text-field v-model="f.note" label="Note (facultative)" maxlength="500" density="compact" hide-details />
          <v-btn type="submit" color="primary" variant="flat" :loading="envoi" :disabled="!cible">Enregistrer</v-btn>
        </form>
        <div v-else class="text-body-medium text-medium-emphasis mb-3">Seuls les administrateurs de la coterie peuvent modifier cette liste.</div>
        <details v-if="admin" class="categories mb-3" @toggle="$event.target.open && ouvreCategories()">
          <summary>Catégories</summary>
          <div v-for="(s, i) in brouillon" :key="i" class="categorie">
            <input v-model="s.couleur" type="color" class="couleur" :aria-label="'Couleur de ' + (s.label || 'la catégorie')">
            <input v-model="s.label" class="nom-cat" maxlength="30" placeholder="Nom de la catégorie" :aria-label="'Nom de la catégorie ' + (i + 1)">
            <v-btn-toggle v-model="s.type" mandatory density="compact" variant="outlined" divided class="type-cat" :aria-label="'Type de ' + (s.label || 'la catégorie')">
              <v-btn value="ennemi" size="x-small">Ennemi</v-btn><v-btn value="ami" size="x-small">Ami</v-btn>
            </v-btn-toggle>
            <span class="sous">{{ compte(s.cle) ? compte(s.cle) + ' ligne' + (compte(s.cle) > 1 ? 's' : '') : '' }}</span>
            <v-btn v-if="!PAR_DEFAUT.includes(s.cle)" icon variant="text" size="x-small" :disabled="compte(s.cle) > 0" :aria-label="'Retirer la catégorie ' + s.label" @click="brouillon.splice(i, 1)">
              <v-icon :icon="mdiDeleteOutline" /><v-tooltip activator="parent">{{ compte(s.cle) ? 'Encore utilisée : déplacez d\'abord ses lignes' : 'Retirer la catégorie' }}</v-tooltip>
            </v-btn>
          </div>
          <div class="d-flex ga-2 mt-2">
            <v-btn size="small" variant="text" :prepend-icon="mdiPlus" :disabled="brouillon.length >= 12" @click="brouillon.push({ label: '', couleur: '#5b6cff', type: 'ennemi' })">Ajouter une catégorie</v-btn>
            <v-spacer />
            <v-btn size="small" color="primary" variant="flat" :loading="envoiCat" @click="enregistreCategories">Enregistrer les catégories</v-btn>
          </div>
        </details>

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
        <!-- Une ligne par inscription, rangées par statut ; la note et l'auteur au survol de l'icône -->
        <template v-for="(s, k) in STATUTS" :key="k">
          <div v-if="parStatut[k].length" class="groupe"><span class="rond" :style="{ background: s.color }" />{{ s.label }} ({{ parStatut[k].length }})</div>
          <div v-for="l in parStatut[k]" :key="l.id" class="ligne">
            <v-checkbox-btn v-if="admin" v-model="coches" :value="l.id" density="compact" :aria-label="'Sélectionner ' + l.nom" class="flex-grow-0" />
            <span class="nom text-truncate">{{ l.nom }}</span>
            <span class="sous">{{ GENRE[l.genre] + (l.genre === 'espece' || l.genre === 'sortes' ? '' : ' ' + l.cible) }}</span>
            <v-spacer />
            <v-tooltip v-if="l.note || l.auteur" :text="infoDe(l)" location="top">
              <template #activator="{ props: a }"><v-icon v-bind="a" :icon="l.note ? mdiNoteTextOutline : mdiInformationOutline" size="16" class="info" tabindex="0" :aria-label="infoDe(l)" /></template>
            </v-tooltip>
            <template v-if="admin">
              <v-btn icon variant="text" size="x-small" :aria-label="'Modifier ' + l.nom" @click="remplit(l)"><v-icon :icon="mdiPencilOutline" /></v-btn>
              <v-btn icon variant="text" size="x-small" :aria-label="'Retirer ' + l.nom" :loading="retrait === l.id" @click="retire(l)"><v-icon :icon="mdiDeleteOutline" /></v-btn>
            </template>
          </div>
        </template>
      </v-card-text>
    </v-card>
  </v-dialog>
</template>

<script setup>
// Liste des trõlls, guildes et monstres surveillés par la coterie ; les admins y ajoutent et retirent.
import { computed, reactive, ref, watch } from 'vue'
import { mdiClose, mdiDeleteOutline, mdiInformationOutline, mdiNoteTextOutline, mdiPencilOutline, mdiPlus } from '@mdi/js'
import { STATUTS, STATUTS_DEFAUT, appliqueStatuts, contientMot } from '../lib/carte'
import { deleteDiplomatie, lotDiplomatie, saveDiplomatie, saveStatuts, searchDiplomatie, searchMobs } from '../lib/api'
import { notify } from '../lib/notify'

const props = defineProps({
  modelValue: Boolean,
  coterieId: { type: Number, required: true },
  lignes: { type: Array, required: true },
  admin: Boolean,
  depart: { type: Object, default: null }, // { genre, cible, nom } : formulaire déjà rempli
})
const emit = defineEmits(['update:modelValue', 'change'])

const GENRE = { troll: 'trõll', guilde: 'guilde', monstre: 'monstre', espece: 'type', sortes: 'toutes sortes' }
const parStatut = computed(() => Object.fromEntries(Object.keys(STATUTS).map((k) => [k, props.lignes.filter((l) => l.statut === k)])))
// Catégories : copie modifiable, enregistrée d'un coup ; celles par défaut se renomment et se recolorent, sans se retirer
const PAR_DEFAUT = STATUTS_DEFAUT.map((s) => s.cle)
const brouillon = ref([])
const envoiCat = ref(false)
const compte = (k) => props.lignes.filter((l) => l.statut === k).length
function ouvreCategories () { brouillon.value = Object.entries(STATUTS).map(([cle, s]) => ({ cle, label: s.label, couleur: s.color, type: s.type })) }
async function enregistreCategories () {
  envoiCat.value = true
  try {
    const l = await saveStatuts(props.coterieId, brouillon.value.map((s) => ({ ...s, label: s.label.trim() })))
    appliqueStatuts(l); ouvreCategories()
    if (!STATUTS[f.statut]) f.statut = Object.keys(STATUTS)[0]
    notify.success('Catégories enregistrées')
  } catch (e) { notify.error(e.message) } finally { envoiCat.value = false }
}
const infoDe = (l) => [l.note, l.auteur && 'par ' + l.auteur].filter(Boolean).join(', ')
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
const tape = computed(() => (f.genre !== 'espece' && typeof choisi.value === 'string' ? choisi.value : ''))
const numeros = computed(() => [...new Set(String(tape.value || '').match(/\d+/g) || [])].map((n) => String(Number(n))))
const indice = computed(() => (numeros.value.length > 1 ? numeros.value.length + ' numéros : ' + numeros.value.join(', ') : ''))
const cible = computed(() => (typeof choisi.value === 'string' ? numeros.value.join(' ') : choisi.value?.cible || ''))
const coches = ref([])
const tous = computed(() => props.lignes.length > 0 && coches.value.length === props.lignes.length)
const lotEnCours = ref(null)
watch(() => props.lignes, (l) => { const ids = new Set(l.map((x) => x.id)); coches.value = coches.value.filter((i) => ids.has(i)) })

function vide () { choisi.value = null; f.cible = ''; propositions.value = [] }
function remplit (l) {
  vide()
  Object.assign(f, { genre: l.genre === 'sortes' ? 'espece' : l.genre, cible: String(l.cible), statut: l.statut || 'ennemi', note: l.note || '' })
  choisi.value = { cle: l.genre + ':' + l.cible, cible: String(l.cible), nom: l.nom + (l.genre === 'sortes' ? ' (toutes sortes)' : ''), genre: l.genre }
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
        // « Mohrg » se retrouve dans « Gros Mohrg » : on peut marquer toutes ses sortes d'un coup
        // D'abord « Mohrg (toutes sortes) », puis chaque sorte tous âges, puis chaque sorte à un âge, par ordre alphabétique
        const alpha = (l) => [...l].sort((a, b) => a.localeCompare(b, 'fr'))
        // Le mot tapé lui-même aussi : « zombi » couvre « Zombi de Dawse », « Trõll Zombi Enflammé »…
        const tapee = s.charAt(0).toUpperCase() + s.slice(1)
        // Sauf « Trõll Zombi » : nom de CdM seulement, les trõlls zombis s'appellent « Zombi de … » sur la carte (« Zombi » les couvre)
        const sortes = alpha(new Set([...noms.filter((n) => noms.some((x) => x !== n && contientMot(x, n))), ...(noms.some((x) => contientMot(x, s)) ? [tapee] : [])]))
          .filter((n) => !/^tr[oõ]ll zombi$/i.test(n))
        l = [...sortes.map((n) => ({ cle: 'sortes:' + n, cible: n, nom: n + ' (toutes sortes)', genre: 'sortes' })),
          ...alpha(noms).map((n) => ({ cle: 'ages:' + n, cible: n, nom: n + ' (tous les âges)' })),
          ...alpha(new Set(ages)).map((n) => ({ cle: n, cible: n, nom: n }))].slice(0, 80)
      } else l = (await searchDiplomatie(f.genre, s, props.coterieId)).map((x) => ({ ...x, cle: x.cible }))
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
    const genre = (typeof choisi.value === 'object' && choisi.value?.genre) || f.genre
    const envoyes = f.genre === 'espece' ? [] : cible.value.split(' ')
    const lignes = await saveDiplomatie(props.coterieId, { genre, cible: cible.value, statut: f.statut, note: f.note })
    emit('change', lignes)
    const inconnus = lignes.filter((l) => l.genre === genre && envoyes.includes(l.cible) && l.nom === 'n° ' + l.cible).map((l) => l.cible)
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
.categories summary { cursor: pointer; font-size: 0.82rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; opacity: 0.8; }
.categorie { display: flex; align-items: center; gap: 8px; margin-top: 6px; }
.type-cat { flex: none; height: 26px !important; }
.couleur { flex: none; width: 30px; height: 26px; padding: 0; border: 0; background: none; cursor: pointer; }
.nom-cat { flex: 1; min-width: 0; height: 28px; padding: 0 8px; font-size: 0.86rem; color: inherit; border: thin solid rgba(var(--v-border-color), 0.4); border-radius: 7px; }
.statuts { justify-self: start; max-width: 100%; }
.statuts:not(.genres) { flex-wrap: wrap; height: auto; }
.genres .v-btn { padding: 0 5px; min-width: 0; letter-spacing: 0; }
.rond { display: inline-block; flex: 0 0 10px; width: 10px; height: 10px; margin-right: 6px; border-radius: 99px; }
.lot { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 6px 0; }
.groupe { display: flex; align-items: center; margin-top: 10px; padding-bottom: 2px; font-size: 0.78rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; opacity: 0.8; border-bottom: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.ligne { display: flex; align-items: center; gap: 6px; min-height: 30px; font-size: 0.86rem; }
.ligne .info { opacity: 0.55; }
.min-w-0 { min-width: 0; }
.nom { min-width: 0; font-weight: 600; }
.sous { flex: none; font-size: 0.74rem; opacity: 0.65; }
</style>
