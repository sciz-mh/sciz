<template>
  <div ref="racine" class="page echos" :class="{ 'pa-3': apercu && !lecture, lecture }">
    <div v-if="!lecture" class="barre">
      <h1 v-if="!apercu" class="page-title d-none d-md-block mr-2">Échos</h1>
      <CoterieSelect v-if="!apercu" :model-value="coterieId" sans-admin sans-perso echos class="flex-0-0" @update:model-value="(c) => router.push({ query: { c } })" />
      <v-tabs v-model="vue" @click="vise = null" density="compact" color="primary" class="flex-0-0">
        <v-tab value="moi">Mes échos<span v-if="nonLusMoi" class="marque ml-2">{{ nonLusMoi }}</span></v-tab>
        <v-tab value="coterie">Échos de la coterie</v-tab>
      </v-tabs>
      <v-spacer />
      <template v-if="r?.admin && vue === 'coterie'">
        <v-btn variant="outlined" size="small" :prepend-icon="mdiAccountMultipleOutline" @click="ouvreGroupes">Groupes</v-btn>
        <v-btn color="primary" variant="flat" size="small" :prepend-icon="mdiPlus" @click="ouvre()">Laisser un écho</v-btn>
      </template>
    </div>

    <v-alert v-if="erreur" type="error" variant="tonal" density="compact">{{ erreur }}</v-alert>
    <div v-else-if="groups.loaded && coterieId === null" class="vide">Rejoignez une coterie pour recevoir les échos de ses admins.</div>
    <v-skeleton-loader v-else-if="!r" type="article@2" class="rounded-lg" />
    <div v-else-if="!liste.length" class="vide">{{ vue === 'moi' ? 'Aucun écho pour vous en ce moment.' : r.admin ? 'Aucun écho. Laissez une consigne à toute la coterie ou à quelques trõlls.' : 'Aucun écho public en ce moment.' }}</div>

    <!-- Accueil du jeu : les titres ; en ouvrir un l'affiche et le marque comme lu -->
    <div v-else-if="lecture" class="titres" @click="agrandit" @keydown.enter="agrandit">
      <details v-for="e in liste" :key="e.id" @toggle="$event.target.open && ouvreTitre(e)">
        <summary><span v-if="!e.lu" class="marque">Nouveau</span><b>{{ e.titre }}</b><span class="de">{{ e.auteur }}, le {{ quand(e.creation) }}</span></summary>
        <!-- HTML nettoyé par le serveur (modules/echos.py) -->
        <!-- eslint-disable-next-line vue/no-v-html -->
        <div class="texte" v-html="affichable(e.texte)" />
      </details>
    </div>

    <ol v-else class="liste" @click="agrandit" @keydown.enter="agrandit">
      <li v-for="(e, i) in liste" :key="e.id" :id="'echo-' + e.id" class="echo" :class="{ expire: e.expire, neuf: neufs.has(e.id), vise: e.id === vise }">
        <div class="rang" :title="'Priorité ' + (i + 1)">{{ i + 1 }}</div>
        <div class="corps">
          <h2 class="titre">{{ e.titre }}</h2>
          <!-- HTML nettoyé par le serveur (modules/echos.py) -->
          <!-- eslint-disable-next-line vue/no-v-html -->
          <div class="texte" v-html="affichable(e.texte)" />
          <div class="infos">
            <span v-if="neufs.has(e.id)" class="marque">Nouveau</span>
            <span v-if="e.expire" class="marque gris">Expiré</span>
            <span v-if="!e.public" class="marque gris">Privé</span>
            <span>Pour : {{ e.general ? 'toute la coterie' : [...(e.noms_groupes || []).map((n) => 'groupe ' + n), ...e.pour.filter((t) => !e.noms_groupes?.length || e.trolls.includes(t.id)).map(nomme)].join(', ') || 'personne' }}</span>
            <span v-if="e.auteur">Par {{ e.auteur }}, le {{ quand(e.creation) }}</span>
            <span v-if="e.expiration">Jusqu'au {{ quand(e.expiration) }}</span>
            <details v-if="r.admin && vue === 'coterie' && e.pour.length" class="lus">
              <summary>Lu par {{ e.pour.filter((t) => t.lu).length }}/{{ e.pour.length }}</summary>
              <div v-if="e.pour.some((t) => t.lu)"><b>Lu :</b> {{ e.pour.filter((t) => t.lu).map(nomme).join(', ') }}</div>
              <div v-if="e.pour.some((t) => !t.lu)"><b>Non lu :</b> {{ e.pour.filter((t) => !t.lu).map(nomme).join(', ') }}</div>
            </details>
          </div>
        </div>
        <div v-if="r.admin && vue === 'coterie'" class="outils">
          <v-btn :icon="mdiArrowUp" size="x-small" variant="text" :disabled="!i || occupe" title="Plus prioritaire" aria-label="Plus prioritaire" @click="deplace(i, -1)" />
          <v-btn :icon="mdiArrowDown" size="x-small" variant="text" :disabled="i === liste.length - 1 || occupe" title="Moins prioritaire" aria-label="Moins prioritaire" @click="deplace(i, 1)" />
          <v-btn :icon="mdiPencilOutline" size="x-small" variant="text" title="Modifier" aria-label="Modifier" @click="ouvre(e)" />
          <v-btn :icon="mdiDeleteOutline" size="x-small" variant="text" color="error" title="Supprimer" aria-label="Supprimer" @click="aSupprimer = { type: 'echo', id: e.id }" />
        </div>
      </li>
    </ol>

    <!-- Écrire -->
    <v-dialog v-model="edition" max-width="720" persistent scrollable>
      <v-card v-if="f" class="card-outlined">
        <v-card-title class="pt-4">{{ f.id ? 'Modifier l\'écho' : 'Laisser un écho' }}</v-card-title>
        <v-card-text>
          <v-text-field ref="champTitre" v-model="f.titre" label="Titre" maxlength="60" density="comfortable" class="mt-1" :error-messages="invalides.titre" />
          <div class="mise" role="toolbar" aria-label="Mise en forme">
            <v-btn v-for="[icone, nom, cmd] in MISE" :key="cmd" :icon="icone" size="small" variant="text" :title="nom" :aria-label="nom" @mousedown.prevent @click="format(cmd)" />
            <button v-for="[c, nom] in COULEURS" :key="c" type="button" class="couleur" :style="{ background: c }" :title="nom" :aria-label="'Texte en ' + nom.toLowerCase()" @mousedown.prevent @click="format('foreColor', c)" />
            <v-btn :icon="mdiFormatClear" size="small" variant="text" title="Retirer la mise en forme" aria-label="Retirer la mise en forme" @mousedown.prevent @click="format('removeFormat')" />
            <v-btn :icon="mdiImagePlusOutline" size="small" variant="text" title="Ajouter une image" aria-label="Ajouter une image" @click="fichier.click()" />
            <input ref="fichier" type="file" accept="image/*" hidden @change="image($event.target.files[0]); $event.target.value = ''">
          </div>
          <div ref="zone" class="zone texte" :class="{ invalide: invalides.texte }" :aria-invalid="!!invalides.texte" contenteditable="true" role="textbox" aria-multiline="true" aria-label="Texte de l'écho" data-vide="Votre consigne. @ pour citer un trõll ou un groupe, Ctrl + V pour coller une image." @paste="colle" @drop="depose" @input="saisit" @keydown="touche" @blur="cite = null" />
          <div v-if="invalides.texte" class="faute">{{ invalides.texte }}</div>
          <div v-if="cite" class="cites" role="listbox" aria-label="Citer un trõll">
            <button v-for="(t, i) in cite.trolls" :key="(t.groupe ? 'g' : '') + t.id" type="button" role="option" :aria-selected="i === cite.rang" :class="{ choisi: i === cite.rang }" @mousedown.prevent="insere(t)">{{ nomme(t) }}</button>
          </div>

          <div class="section-title mt-4">Pour qui</div>
          <div class="choix">
            <v-btn-toggle v-model="f.general" mandatory density="compact" variant="outlined" divided color="primary" aria-label="Pour qui">
              <v-btn size="small" :value="true">Toute la coterie</v-btn>
              <v-btn size="small" :value="false">Des trõlls choisis</v-btn>
            </v-btn-toggle>
            <v-btn-toggle :model-value="f.general || f.public" :disabled="f.general" mandatory density="compact" variant="outlined" divided color="primary" aria-label="Qui peut le lire" @update:model-value="f.public = $event">
              <v-btn size="small" :value="false" title="Lu seulement par ses destinataires et les admins">Privé</v-btn>
              <v-btn size="small" :value="true" title="Les autres membres peuvent aussi le lire">Public</v-btn>
            </v-btn-toggle>
            <v-text-field v-model="f.expiration" type="datetime-local" label="Expiration (facultative)" density="compact" hide-details="auto" clearable class="expiration" :error-messages="invalides.expiration" />
          </div>
          <div v-if="!f.general" ref="pourQui" tabindex="-1" class="mt-2 pour" :class="{ invalide: invalides.pour }">
            <div v-if="invalides.pour" class="faute">{{ invalides.pour }}</div>
            <Destinataires v-model:trolls="f.trolls" v-model:groupes="f.groupes" :membres="r.membres" :tous-groupes="r.groupes" />
          </div>

          <v-alert v-if="erreurEdition" ref="alerte" type="error" variant="tonal" density="compact" class="mt-3">{{ erreurEdition }}</v-alert>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn @click="edition = false">Annuler</v-btn>
          <v-btn color="primary" variant="flat" :loading="occupe" @click="enregistre">Enregistrer</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Groupes -->
    <v-dialog v-model="listeGroupes" max-width="560" scrollable>
      <v-card v-if="r" class="card-outlined">
        <v-card-title class="pt-4">Groupes de trõlls</v-card-title>
        <v-card-text>
          <template v-if="!g">
            <p class="text-body-medium text-medium-emphasis mb-2">Un écho adressé à un groupe suit ce groupe : un trõll ajouté le reçoit aussi.</p>
            <div v-for="x in r.groupes" :key="x.id" class="d-flex align-center ga-1 groupe">
              <div class="flex-1-1"><b>{{ x.nom }}</b> <span class="text-medium-emphasis">({{ x.trolls.length }})</span><div class="text-body-small text-medium-emphasis">{{ r.membres.filter((t) => x.trolls.includes(t.id)).map((t) => t.nom).join(', ') }}</div></div>
              <v-btn :icon="mdiPencilOutline" size="small" variant="text" :aria-label="'Modifier ' + x.nom" @click="g = { id: x.id, nom: x.nom, trolls: [...x.trolls] }" />
              <v-btn :icon="mdiDeleteOutline" size="small" variant="text" color="error" :aria-label="'Supprimer ' + x.nom" @click="aSupprimer = { type: 'groupe', id: x.id }" />
            </div>
            <div v-if="!r.groupes.length" class="text-medium-emphasis">Aucun groupe.</div>
          </template>
          <template v-else>
            <v-text-field v-model="g.nom" label="Nom du groupe" maxlength="40" density="comfortable" autofocus />
            <Destinataires v-model:trolls="g.trolls" :membres="r.membres" raccourcis />
          </template>
          <v-alert v-if="erreurEdition" ref="alerte" type="error" variant="tonal" density="compact" class="mt-3">{{ erreurEdition }}</v-alert>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <template v-if="g">
            <v-btn @click="g = null; erreurEdition = ''">Annuler</v-btn>
            <v-btn color="primary" variant="flat" :loading="occupe" @click="enregistreGroupe">Enregistrer</v-btn>
          </template>
          <template v-else>
            <v-btn @click="listeGroupes = false">Fermer</v-btn>
            <v-btn color="primary" variant="flat" @click="g = { nom: '', trolls: [...choisis] }">Nouveau groupe</v-btn>
          </template>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <ConfirmDialog
      :model-value="!!aSupprimer" :loading="occupe" confirm="Supprimer"
      :title="aSupprimer?.type === 'groupe' ? 'Supprimer ce groupe ?' : 'Supprimer cet écho ?'"
      :text="aSupprimer?.type === 'groupe' ? 'Ses trõlls restent destinataires des échos déjà écrits.' : 'Il disparaît pour tous ses destinataires.'"
      @update:model-value="aSupprimer = null" @confirm="supprime"
    />
  </div>
</template>

<script setup>
// Échos : les consignes des admins de la coterie, par priorité. Aussi affichée dans le jeu par l'extension (aperçu).
import { computed, markRaw, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { mdiAccountMultipleOutline, mdiArrowDown, mdiArrowUp, mdiDeleteOutline, mdiFormatBold, mdiFormatClear, mdiFormatItalic, mdiFormatListBulleted, mdiFormatListNumbered, mdiFormatStrikethrough, mdiFormatUnderline, mdiImagePlusOutline, mdiPencilOutline, mdiPlus } from '@mdi/js'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import CoterieSelect from '../components/CoterieSelect.vue'
import Destinataires from '../components/Destinataires.vue'
import { deleteEcho, deleteEchoGroupe, getEchos, luEchos, ordreEchos, saveEcho, saveEchoGroupe } from '../lib/api'
import { CLE_ECHOS, chargeNonLus, coterieEchos, groups, loadGroups, nonLus } from '../lib/coteries'
import { notify } from '../lib/notify'
import { apercu, brouillonApercu, session } from '../lib/session'

const route = useRoute()
const router = useRouter()
const MISE = [[mdiFormatBold, 'Gras', 'bold'], [mdiFormatItalic, 'Italique', 'italic'], [mdiFormatUnderline, 'Souligné', 'underline'], [mdiFormatStrikethrough, 'Barré', 'strikeThrough'], [mdiFormatListBulleted, 'Liste', 'insertUnorderedList'], [mdiFormatListNumbered, 'Liste numérotée', 'insertOrderedList']]
const COULEURS = [['#d32f2f', 'Rouge'], ['#c86400', 'Orange'], ['#2e8b3d', 'Vert'], ['#1f78c8', 'Bleu'], ['#8e44ad', 'Violet']] // celles de modules/echos.py
const TAILLE_MAX = 900000 // celle de modules/echos.py

const lecture = apercu && route.query.lecture !== undefined // sur la page d'accueil du jeu
const racine = ref(null)
const r = ref(null)
// « Mes échos » : ceux qui me sont adressés. « Échos de la coterie » : les publics, et tous pour un admin (qui les gère là)
const vue = ref('moi')
const liste = computed(() => (r.value?.echos || []).filter((e) => vue.value === 'moi' ? e.moi && !e.expire : r.value.admin || e.public))
const neufs = reactive(new Set())
const nonLusMoi = computed(() => (r.value?.echos || []).filter((e) => e.moi && !e.lu && !e.expire && !neufs.has(e.id)).length)
const erreur = ref('')
const occupe = ref(false)
// Trõlls cochés dans la vue du jeu
const choisis = String(route.query.t || '').split(',').map(Number).filter(Boolean)

// Sans coterie dans l'adresse : la dernière consultée, sauf si un écho attend seulement ailleurs. Décidé à l'arrivée, pour
// qu'un écho laissé entre-temps ne change pas la page sous les yeux du lecteur
const choix = ref(null)
let pret = false
function choisit () {
  const derniere = groups.coteries.find((x) => x.id === coterieEchos.value)
  choix.value = (derniere && nonLus[derniere.id] ? derniere : groups.coteries.find((x) => nonLus[x.id]) || derniere || groups.coteries[0])?.id ?? null
}
if (!apercu) {
  Promise.all([loadGroups(), chargeNonLus().catch(() => {})]).then(() => { pret = true; choisit() }).catch((e) => { erreur.value = e.message })
  watch(() => route.query.c, (c) => { if (c === undefined && pret) choisit() })
}
const coterieId = computed(() => {
  if (apercu) return Number(route.query.c)
  return groups.coteries.find((x) => x.id === Number(route.query.c))?.id ?? choix.value
})

const nomme = (t) => t.groupe ? 'Groupe ' + t.nom : `${t.nom} (${t.id})`
const quand = (d) => d.replace(/^(\d+)-(\d+)-(\d+)T(\d+):(\d+)$/, '$3/$2/$1 à $4h$5')

let tour = 0
watch(coterieId, async (c) => {
  if (c === null) return
  const ce = ++tour
  r.value = null
  erreur.value = ''
  neufs.clear()
  try {
    const d = await getEchos(c)
    if (ce !== tour) return
    r.value = d
    if (vise.value) montre(vise.value)
    if (!apercu) { coterieEchos.value = c; localStorage.setItem(CLE_ECHOS, JSON.stringify(c)) }
    const repris = d.admin ? brouillonApercu : null
    if (choisis.length && d.admin) ouvre(repris && !repris.id ? { ...repris, general: false, trolls: d.membres.map((t) => t.id).filter((id) => choisis.includes(id)) } : null)
    else if (repris) ouvre(repris)
    await marque(c)
  } catch (e) { if (ce === tour && !r.value) erreur.value = e.message }
}, { immediate: true })

// Écho choisi dans le menu de l'extension : la page va dessus, et lui seul devient lu, jusqu'au prochain changement d'onglet
const vise = ref(Number(route.query.e) || null)
function montre (id) {
  const e = r.value?.echos.find((x) => x.id === id)
  vise.value = e ? id : null
  if (!e) return
  vue.value = e.moi ? 'moi' : 'coterie'
  nextTick(() => document.getElementById('echo-' + id)?.scrollIntoView())
}

// Lus quand « Mes échos » les affiche
async function marque (c) {
  if (vue.value !== 'moi' || lecture) return // sur l'accueil : quand on ouvre le titre
  const lus = r.value.echos.filter((e) => (!vise.value || e.id === vise.value) && e.moi && !e.lu && !e.expire).map((e) => e.id)
  lus.forEach((id) => neufs.add(id))
  if (lus.length) signale(c, (await luEchos(c, lus)).non_lus, lus)
}

async function ouvreTitre (e) {
  if (e.lu) return
  const c = coterieId.value
  try {
    const { non_lus: n } = await luEchos(c, [e.id])
    e.lu = true
    signale(c, n, [e.id])
  } catch { /* reste « nouveau » : à la prochaine ouverture */ }
}

// Dans le jeu : l'extension prévient qu'un écho vient d'arriver, et attend la hauteur de la page d'accueil
let enAttente = false
watch(vue, () => { if (r.value) marque(coterieId.value).catch(() => {}) }) // au prochain affichage
async function relit () {
  enAttente = edition.value || listeGroupes.value || !!aSupprimer.value || occupe.value // après l'écriture en cours
  const c = coterieId.value
  if (!apercu) chargeNonLus().catch(() => {}) // les autres coteries
  if (enAttente || !r.value) return
  const avant = r.value
  try {
    const d = await getEchos(c)
    if (r.value !== avant || edition.value || listeGroupes.value || occupe.value) return
    r.value = d
    await marque(c)
  } catch { /* les échos déjà affichés restent */ }
}
const ecoute = (e) => {
  if (e.source !== window.parent) return
  if (e.data?.sciz_vise !== undefined) { vise.value = null; if (e.data.sciz_vise) montre(e.data.sciz_vise) }
  if (e.data?.sciz_maj) relit()
}
// Modifié ailleurs (autre onglet, jeu, autre admin) : relu toutes les 10 s et au retour sur l'onglet. Dans le jeu, c'est
// l'extension qui le demande : une page dans une fenêtre réduite se croit visible et passerait des échos en « lu »
const RELECTURE = 10000
const suit = () => { if (!apercu && !document.hidden) relit() }
const horloge = setInterval(suit, RELECTURE)
let mesure = null
onMounted(() => {
  document.addEventListener('visibilitychange', suit)
  if (apercu) window.addEventListener('message', ecoute)
  if (!lecture) return
  const dit = () => { if (r.value) window.parent.postMessage({ sciz_hauteur: { total: liste.value.length, h: Math.ceil(racine.value.getBoundingClientRect().height) } }, '*') }
  mesure = new ResizeObserver(dit)
  mesure.observe(racine.value)
  watch(r, dit, { flush: 'post' })
})
onBeforeUnmount(() => { clearInterval(horloge); document.removeEventListener('visibilitychange', suit); window.removeEventListener('message', ecoute); mesure?.disconnect() })

function signale (c, n, lus = []) {
  nonLus[c] = n
  if (apercu) window.parent.postMessage({ sciz_echos: { coterie: c, n, lus } }, '*') // des nombres, rien de privé
}

// Chaque écriture rend la page à jour
async function envoie (appel, reussi) {
  occupe.value = true
  erreurEdition.value = ''
  try {
    r.value = await appel
    reussi?.()
  } catch (e) {
    if (edition.value || listeGroupes.value) {
      erreurEdition.value = e.message
      nextTick(() => alerte.value?.$el.scrollIntoView({ block: 'nearest' }))
    }
    else notify.error(e.message)
  } finally { occupe.value = false }
}

function deplace (i, sens) {
  const ids = r.value.echos.map((e) => e.id)
  ids.splice(i + sens, 0, ...ids.splice(i, 1))
  envoie(ordreEchos(coterieId.value, ids))
}

const aSupprimer = ref(null)
function supprime () {
  const { type, id } = aSupprimer.value
  envoie((type === 'groupe' ? deleteEchoGroupe : deleteEcho)(coterieId.value, id)).then(() => { aSupprimer.value = null })
}

// Écrire
const edition = ref(false)
const erreurEdition = ref('')
const alerte = ref(null)
const pourQui = ref(null)
const essaye = ref(false) // un premier « Enregistrer » refusé : les champs en faute restent rouges jusqu'à correction
const invalides = ref({})
const f = ref(null)
const zone = ref(null)
const champTitre = ref(null)
const fichier = ref(null)
async function ouvre (e) {
  vue.value = 'coterie'
  essaye.value = false
  invalides.value = {}
  erreurEdition.value = ''
  f.value = e
    ? { id: e.id, titre: e.titre, general: e.general, public: e.public && !e.general, // de toute la coterie à quelques trõlls : privé par défaut
        trolls: [...e.trolls], groupes: [...e.groupes], expiration: e.expiration }
    : { titre: '', general: !choisis.length, public: false, trolls: r.value.membres.map((t) => t.id).filter((id) => choisis.includes(id)), groupes: [], expiration: null }
  edition.value = true
  await nextTick()
  zone.value.innerHTML = e?.texte || ''
  brouillon()
  ;(e?.titre ? zone.value : champTitre.value).focus()
}
// Dans le jeu, chaque action recharge la page : l'extension garde l'écho en cours d'écriture
const garde = (b) => { if (apercu) window.parent.postMessage({ sciz_brouillon: { coterie: coterieId.value, texte: b && JSON.stringify(b) } }, '*') }
const brouillon = () => { if (zone.value) garde({ ...f.value, texte: zone.value.innerHTML }) }
watch(f, () => { if (edition.value) brouillon() }, { deep: true })
watch(edition, (oui) => { if (!oui) garde(null) })

// Citer un trõll : « @ » puis un bout de son nom. Le serveur en fait un destinataire
const cite = ref(null) // { trolls, rang, noeud, debut, fin }
const simple = (x) => x.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
function saisit () {
  brouillon()
  if (essaye.value) verifie()
  cite.value = null
  const { anchorNode: noeud, anchorOffset: fin } = getSelection()
  const m = noeud?.nodeType === 3 && zone.value.contains(noeud) && !noeud.parentElement.closest('[data-troll], [data-groupe]') && /(?:^|[\s(])@([^@\n]{0,30})$/.exec(noeud.data.slice(0, fin))
  if (!m) return
  const groupes = r.value.groupes.map((g) => ({ id: g.id, nom: g.nom, groupe: true }))
  const trolls = [...groupes, ...r.value.membres].filter((t) => simple(nomme(t)).includes(simple(m[1]))).slice(0, 8)
  if (trolls.length) cite.value = { trolls, rang: 0, noeud: markRaw(noeud), debut: fin - m[1].length - 1, fin }
}
function insere (t) {
  const { noeud, debut, fin } = cite.value
  cite.value = null
  const nom = Object.assign(document.createElement('span'), { textContent: '@' + t.nom, contentEditable: 'false' })
  nom.dataset[t.groupe ? 'groupe' : 'troll'] = t.id
  const espace = document.createTextNode('\u00a0')
  const zoneAt = document.createRange()
  zoneAt.setStart(noeud, debut)
  zoneAt.setEnd(noeud, fin)
  zoneAt.deleteContents()
  zoneAt.insertNode(espace)
  zoneAt.insertNode(nom)
  getSelection().collapse(espace, 1)
  cocheCites()
  brouillon()
}
// Avec « Des trõlls choisis », un trõll ou un groupe cité est toujours coché, comme sur le serveur
function cocheCites () {
  if (!edition.value || !zone.value || f.value.general) return
  for (const [cle, tous, genre] of [['trolls', r.value.membres, 'troll'], ['groupes', r.value.groupes, 'groupe']]) {
    const cites = [...zone.value.querySelectorAll(`[data-${genre}]`)].map((x) => Number(x.dataset[genre]))
    const manque = tous.map((t) => t.id).filter((id) => cites.includes(id) && !f.value[cle].includes(id))
    if (manque.length) f.value[cle] = [...f.value[cle], ...manque]
  }
}
watch(() => [f.value?.general, f.value?.trolls, f.value?.groupes], cocheCites)
function touche (e) {
  const c = cite.value
  if (!c) return
  const pas = { ArrowDown: 1, ArrowUp: -1, Tab: e.shiftKey ? -1 : 1 }[e.key]
  if (pas) c.rang = (c.rang + pas + c.trolls.length) % c.trolls.length
  else if (e.key === 'Enter') insere(c.trolls[c.rang])
  else if (e.key === 'Escape') cite.value = null
  else return
  e.preventDefault()
  e.stopPropagation()
}
// Le lecteur se repère : son propre nom ressort plus que les autres
const enEvidence = (html) => [`data-troll="${session.user?.id}"`, ...(r.value.mes_groupes || []).map((g) => `data-groupe="${g}"`)]
  .reduce((h, a) => h.replaceAll(a, a + ' class="moi"'), html)

// Images en miniature : un clic les met à leur taille d'origine, un autre les réduit
const affichable = (html) => enEvidence(html).replaceAll('<img ', '<img tabindex="0" role="button" title="Agrandir ou réduire" ')
function agrandit (e) { if (e.target.matches('.texte img')) e.target.classList.toggle('grande') }

// shortcut: execCommand est déprécié mais présent partout, à remplacer le jour où un navigateur le retire
const format = (cmd, valeur) => { zone.value.focus(); document.execCommand(cmd, false, valeur) }

// Une image réduite à 1280 px : l'écho entier doit tenir sous TAILLE_MAX
async function image (fic) {
  if (!fic) return
  try {
    const im = await createImageBitmap(fic)
    const k = Math.min(1, 1280 / Math.max(im.width, im.height))
    const c = Object.assign(document.createElement('canvas'), { width: Math.round(im.width * k), height: Math.round(im.height * k) })
    const x = c.getContext('2d')
    x.fillStyle = '#fff' // le JPEG n'a pas de transparence
    x.fillRect(0, 0, c.width, c.height)
    x.drawImage(im, 0, 0, c.width, c.height)
    const url = c.toDataURL('image/jpeg', 0.82)
    if (zone.value.innerHTML.length + url.length > TAILLE_MAX) throw new Error('Trop d\'images dans cet écho : retirez-en une.')
    format('insertHTML', `<img src="${url}" alt="">`)
    erreurEdition.value = ''
  } catch (e) { erreurEdition.value = e.name === 'InvalidStateError' ? 'Cette image est illisible.' : e.message }
}
// Collé ou déposé : une image, sinon du texte sans la mise en forme d'origine
function recoit (donnees) {
  const im = [...donnees.files].find((x) => x.type.startsWith('image/'))
  const texte = donnees.getData('text/plain')
  if (im) image(im)
  else if (texte) format('insertText', texte)
}
const colle = (e) => { e.preventDefault(); recoit(e.clipboardData) }
const depose = (e) => { e.preventDefault(); recoit(e.dataTransfer) }

function verifie () {
  const e = {}
  if (!f.value.titre.trim()) e.titre = 'Donnez un titre.'
  if (!zone.value.textContent.trim() && !zone.value.querySelector('img')) e.texte = 'Écrivez la consigne.'
  if (zone.value.closest('.v-card').querySelector('.expiration input').validity.badInput) e.expiration = 'Date incomplète.'
  if (!f.value.general && !f.value.trolls.length && !f.value.groupes.length) e.pour = 'Choisissez au moins un trõll ou un groupe.'
  invalides.value = e
  return e
}
watch(f, () => { if (essaye.value && zone.value) verifie() }, { deep: true, flush: 'post' })
async function enregistre () {
  const e = verifie()
  essaye.value = true
  const premier = Object.keys(e)[0]
  if (premier) {
    await nextTick()
    const champ = { titre: champTitre.value.$el, texte: zone.value, expiration: zone.value.closest('.v-card').querySelector('.expiration'), pour: pourQui.value }[premier]
    champ.scrollIntoView({ block: 'nearest' })
    ;(champ.querySelector('input:not([type=checkbox])') || champ).focus()
    return
  }
  envoie(saveEcho(coterieId.value, { ...f.value, texte: zone.value.innerHTML }), () => {
    edition.value = false
    signale(coterieId.value, nonLusMoi.value) // la pastille suit tout de suite
  })
}

// Groupes
const listeGroupes = ref(false)
const g = ref(null)
function ouvreGroupes () { g.value = null; erreurEdition.value = ''; listeGroupes.value = true }
function enregistreGroupe () { envoie(saveEchoGroupe(coterieId.value, g.value), () => { g.value = null }) }

// Fin d'une écriture : l'écho arrivé entre-temps s'affiche
watch(() => edition.value || listeGroupes.value || !!aSupprimer.value || occupe.value, (oui) => { if (!oui && enAttente) relit() })
</script>

<style scoped>
.echos { max-width: 900px; }
.page.lecture { max-width: none; padding: 6px; }
.choix { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; margin-top: 8px; }
.barre { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-bottom: 16px; }
.vide { padding: 32px 0; text-align: center; color: rgba(var(--v-theme-on-surface), 0.7); }
.liste { list-style: none; padding: 0; display: grid; gap: 10px; }
.echo { display: flex; gap: 12px; padding: 12px 14px; border: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); border-radius: 10px; background: rgb(var(--v-theme-surface)); }
.echo.neuf { border-color: rgb(var(--v-theme-primary)); box-shadow: inset 4px 0 rgb(var(--v-theme-primary)); }
.echo.expire .corps { opacity: 0.55; }
.rang { flex: none; width: 28px; height: 28px; display: grid; place-items: center; border-radius: 50%; font-weight: 700; background: rgba(var(--v-theme-primary), 0.15); }
.corps { flex: 1; min-width: 0; }
.titre { font-size: 1.05rem; font-weight: 700; line-height: 1.35; margin-bottom: 2px; overflow-wrap: anywhere; }
.texte { overflow-wrap: anywhere; line-height: 1.45; }
.texte :deep(img) { max-width: 180px; max-height: 120px; display: block; margin: 6px 0; border-radius: 6px; cursor: zoom-in; }
.texte :deep(img.grande) { max-width: none; max-height: none; cursor: zoom-out; }
.texte:has(.grande) { overflow-x: auto; }
.titres details { border: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); border-radius: 6px; background: rgb(var(--v-theme-surface)); font-size: 0.9rem; }
.titres details + details { margin-top: 4px; }
.titres summary { padding: 3px 10px; cursor: pointer; overflow-wrap: anywhere; }
.titres summary .marque { margin-right: 8px; font-size: 0.75rem; }
.titres .de { margin-left: 10px; font-size: 0.75rem; opacity: 0.7; }
.titres .texte { padding: 2px 10px 8px 24px; }
.texte :deep(ul), .texte :deep(ol) { padding-left: 24px; }
.texte :deep(a) { color: rgb(var(--v-theme-primary)); }
.infos { display: flex; flex-wrap: wrap; gap: 3px 12px; align-items: baseline; margin-top: 8px; font-size: 0.8rem; color: rgba(var(--v-theme-on-surface), 0.7); }
.echo { scroll-margin-top: 76px; }
.echo.vise { outline: 2px solid rgb(var(--v-theme-primary)); outline-offset: 2px; }
.marque { padding: 0 7px; border-radius: 99px; font-weight: 600; background: rgb(var(--v-theme-primary)); color: rgb(var(--v-theme-on-primary)); }
.marque.gris { background: rgba(var(--v-theme-on-surface), 0.14); color: inherit; }
.lus summary { cursor: pointer; }
.outils { flex: none; display: grid; grid-template-columns: auto auto; align-content: start; }
.couleur { width: 18px; height: 18px; margin: 0 3px; border-radius: 50%; border: thin solid rgba(var(--v-border-color), 0.5); cursor: pointer; }
.mise { display: flex; flex-wrap: wrap; align-items: center; border: thin solid rgba(var(--v-border-color), 0.3); border-bottom: 0; border-radius: 8px 8px 0 0; }
.zone { min-height: 130px; padding: 10px 12px; border: thin solid rgba(var(--v-border-color), 0.3); border-radius: 0 0 8px 8px; }
.texte :deep([data-troll]), .texte :deep([data-groupe]) { padding: 0 3px; border-radius: 4px; font-weight: 600; color: rgb(var(--v-theme-primary)); background: rgba(var(--v-theme-primary), 0.12); }
.texte :deep(.moi) { color: rgb(var(--v-theme-on-primary)); background: rgb(var(--v-theme-primary)); }
.cites { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
.cites button { padding: 2px 8px; font-size: 0.8rem; border: thin solid rgba(var(--v-border-color), 0.4); border-radius: 99px; background: none; color: inherit; }
.cites .choisi { color: rgb(var(--v-theme-on-primary)); background: rgb(var(--v-theme-primary)); }
.zone.invalide, .pour.invalide { border: 2px solid rgb(var(--v-theme-error)); }
.pour.invalide { padding: 6px; border-radius: 8px; }
.v-card-text > * { scroll-margin: 14px; }
.pour:focus { outline: none; }
.faute { margin: 4px 0; font-size: 0.8rem; color: rgb(var(--v-theme-error)); }
.zone:focus { outline: 2px solid rgb(var(--v-theme-primary)); }
.zone:empty::before { content: attr(data-vide); opacity: 0.55; }
.expiration { flex: 0 1 240px; min-width: 200px; }
.groupe { padding: 6px 0; border-bottom: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
</style>
