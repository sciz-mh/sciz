<template>
  <div class="page vue-carte" :class="{ apercu }">
    <div v-if="!apercu" class="head">
      <div class="d-none d-md-block">
        <h1 class="page-title">Carte</h1>
        <div class="page-subtitle">{{ commune ? 'Les lieux et les monstres du Hall, pour tous et sans aucune donnée de coterie.' : 'Ce que voient les membres de la coterie, sur la carte du Hall.' }}</div>
      </div>
      <v-spacer class="d-none d-md-flex" />
      <CoterieSelect :model-value="coterieId" commune class="head-select" @update:model-value="(id) => router.replace('/carte/' + (id === COMMUNE.id ? 'communautaire' : id))" />
    </div>

    <v-empty-state v-if="erreur && !donnees" :icon="mdiMapMarkerOffOutline" title="Carte indisponible" :text="erreur">
      <template #actions><v-btn color="primary" @click="charge">Réessayer</v-btn></template>
    </v-empty-state>

    <div v-else class="plan" :style="desktop ? { gridTemplateColumns: largeur + 'px minmax(0, 1fr)' } : undefined">
      <!-- Réglages : colonne sur grand écran, tiroir du bas sur mobile -->
      <component :is="desktop ? 'aside' : VBottomSheet" v-bind="desktop ? { class: 'reglages' } : { modelValue: tiroir, scrollable: true, eager: true, 'onUpdate:modelValue': (v) => { tiroir = v } }">
        <div v-if="desktop" class="poignee" role="separator" aria-orientation="vertical" aria-label="Largeur du panneau" :aria-valuenow="largeur" tabindex="0" title="Glisser pour changer la largeur"
             @pointerdown="tireLargeur" @keydown.left.prevent="largeur = borneLargeur(largeur - 20)" @keydown.right.prevent="largeur = borneLargeur(largeur + 20)" />
        <v-card class="card-outlined pa-3 reglages-carte">
          <form role="search" @submit.prevent="cherche">
            <label class="section-title" for="carte-cible">Recherche</label>
            <div class="rang mt-2">
              <input id="carte-cible" v-model="cible" type="search" class="champ large" placeholder="Numéro ou nom, puis Entrée" autocomplete="off" enterkeyhint="search" :disabled="!donnees || donnees.partiel">
            </div>
          </form>

          <details open class="mt-3">
            <summary class="section-title">Filtre<v-btn v-if="trouves" size="x-small" variant="text" class="efface" @click.prevent="effaceRecherche">Effacer</v-btn></summary>
            <div class="rang mt-2">
              <input v-model="recherche" type="search" class="champ large" placeholder="Nom, âge, guilde, numéro" aria-label="Filtrer : Entrée ajoute le critère" autocomplete="off" @keydown.enter.prevent="ajouteCritere">
            </div>
            <div v-if="liste.length" class="bulles mt-1" aria-label="Critères : tous les mots de l'un d'eux">
              <template v-for="(c, i) in liste" :key="c">
                <span v-if="i" class="ou">ou</span>
                <v-chip size="small" closable :close-label="'Retirer ' + c" @click:close="liste = liste.filter((x) => x !== c)">{{ c }}</v-chip>
              </template>
            </div>
            <div class="rang mt-2">
              <span class="flex-grow-1">Niveau</span>
              <input v-model="nivMin" type="number" min="0" max="999" class="champ court" placeholder="min" aria-label="Niveau minimum des monstres">à
              <input v-model="nivMax" type="number" min="0" max="999" class="champ court" placeholder="max" aria-label="Niveau maximum des monstres">
            </div>
            <div class="rang mt-2">
              <span>Famille</span>
              <v-select v-model="familles" :items="toutesFamilles" multiple placeholder="Toutes" aria-label="Famille de monstres" persistent-placeholder hide-details density="compact" class="fin flex-grow-1">
                <template #selection="{ item, index }"><span v-if="index === 0" class="text-truncate">{{ item }}<template v-if="familles.length > 1"> +{{ familles.length - 1 }}</template></span></template>
              </v-select>
            </div>
            <div v-if="trouves" class="rang mt-2">
              <span class="text-body-small flex-grow-1">{{ fmt(trouves.length) }} trouvé{{ trouves.length > 1 ? 's' : '' }}</span>
              <v-btn size="x-small" variant="text" :disabled="!trouves.length" @click="fenetre = 'trouves'">Consulter</v-btn>
            </div>
          </details>

          <details ref="blocTrajet" class="mt-3" :open="!!(trajetDe || trajetVers)">
            <summary class="section-title">Trajet</summary>
            <TrajetPanel v-if="donnees" v-model:depart="trajetDe" v-model:arrivee="trajetVers" v-model:opts="trajetOpts" class="mt-2" :moi="donnees.moi || null" :terrain="leTerrain" :pret="pret" :lieux="lieuxVus" @trajet="traceTrajet" />
          </details>

          <template v-if="coterieId > 0">
            <div class="rang mt-3">
              <div class="section-title flex-grow-1">Diplomatie</div>
              <v-btn size="x-small" variant="text" :disabled="!donnees" @click="ouvreDiplo(null)">{{ donnees?.admin ? 'Modifier' : 'Voir la liste' }}</v-btn>
            </div>
            <div v-if="donnees && !surveilles.length" class="text-body-small text-medium-emphasis">{{ donnees.diplomatie.length ? 'Personne de la liste n\'est en vue.' : 'Aucun ennemi, ami ou monstre à surveiller n\'est inscrit.' }}</div>
            <div v-else-if="surveilles.length" class="rang">
              <span class="text-body-small flex-grow-1">{{ [enVue && `${fmt(enVue)} en vue`, surveilles.length > enVue && `${fmt(surveilles.length - enVue)} plus visible${surveilles.length - enVue > 1 ? 's' : ''}`].filter(Boolean).join(', ') }}</span>
              <v-btn size="x-small" variant="text" @click="fenetre = 'diplo'">Consulter</v-btn>
            </div>
          </template>

          <div class="rang mt-3">
            <span class="section-title">Profondeur</span>
            <span class="flex-grow-1 valeur">{{ toutN ? 'toutes' : n[0] === n[1] ? `N ${n[0]}` : `N ${n[1]} à ${n[0]}` }}</span>
            <v-btn v-if="!toutN" icon size="x-small" density="compact" variant="text" aria-label="Toutes les profondeurs" @click="n = [N_MIN, 0]"><v-icon :icon="mdiClose" /><v-tooltip activator="parent">Toutes les profondeurs</v-tooltip></v-btn>
            <v-btn v-if="donnees?.moi" icon size="x-small" density="compact" variant="text" aria-label="5 niveaux autour de mon trõll, 5 de plus à chaque clic" @click="autourDeMoi"><v-icon :icon="mdiCrosshairsGps" /><v-tooltip activator="parent">5 niveaux autour de mon trõll, 5 de plus à chaque clic</v-tooltip></v-btn>
          </div>
          <v-range-slider v-model="n" :min="N_MIN" :max="0" :step="1" hide-details density="compact" color="primary" :thumb-size="14" :track-size="3" class="curseur" aria-label="Profondeur" />

          <div class="rang mt-1">
            <span class="section-title flex-grow-1">Vu depuis</span>
            <v-btn-toggle v-model="jours" mandatory variant="outlined" divided color="primary" class="durees">
              <v-btn :value="1" size="x-small">24 h</v-btn><v-btn :value="7" size="x-small">7 j</v-btn><v-btn :value="30" size="x-small">30 j</v-btn>
            </v-btn-toggle>
          </div>

          <div class="rang mt-3">
            <div class="section-title flex-grow-1">Afficher</div>
            <v-btn size="x-small" variant="text" @click="cats = CATEGORIES.map((c) => c.key)">Tout</v-btn>
            <v-btn size="x-small" variant="text" @click="cats = []; figees = []">Rien</v-btn>
          </div>
          <button v-for="c in categories" :key="c.key" type="button" class="categorie" role="checkbox" :aria-checked="figees.includes(c.key) ? 'mixed' : cats.includes(c.key)"
                  :title="figees.includes(c.key) ? 'Affichée sans filtre. Clic : cachée' : cats.includes(c.key) ? 'Affichée, filtrée. Clic : affichée sans filtre' : 'Cachée. Clic : affichée'" @click="bascule(c.key)">
            <v-icon :icon="figees.includes(c.key) ? mdiLock : cats.includes(c.key) ? mdiCheckboxMarked : mdiCheckboxBlankOutline" size="18" :color="cats.includes(c.key) ? c.color : undefined" />
            <span class="pastille" :class="c.danger && 'hachures ' + c.key" :style="{ background: c.danger ? undefined : c.color }" />
            <span class="flex-grow-1">{{ c.label }}<span v-if="COULEUR_COTERIE[c.key] && coterieId > 0" class="dont"><span class="pastille" :style="{ background: COULEUR_COTERIE[c.key] }" /> Coterie</span></span>
            <span class="compte">{{ fmt((comptes[c.key] || 0) + (c.key === 'danger' ? trous.size : 0)) }}</span>
          </button>
        </v-card>
      </component>

      <div class="zone">
        <div class="barre">
          <v-btn v-if="!desktop" size="small" variant="tonal" :prepend-icon="mdiTune" @click="tiroir = true">Recherche et filtres</v-btn>
          <v-btn v-if="donnees?.moi" size="small" variant="tonal" :prepend-icon="mdiCrosshairsGps" @click="surMoi">Mon trõll</v-btn>
          <v-btn size="small" variant="tonal" @click="vue = { x: 0, y: 0, z: VUE_MAX }">0 / 0</v-btn>
          <form class="aller" @submit.prevent="aller"><input v-model="saisie" aria-label="Aller à une position X / Y" placeholder="X / Y" maxlength="12"><v-btn size="small" variant="text" type="submit">Aller</v-btn></form>
          <v-spacer />
          <v-btn icon size="small" variant="text" aria-label="Actualiser" :loading="chargement" @click="charge"><v-icon :icon="mdiRefresh" /><v-tooltip activator="parent">Actualiser</v-tooltip></v-btn>
          <v-btn icon size="small" variant="text" aria-label="Copier le lien de cette vue" @click="copyText(lien(), commune ? 'Lien copié : tout inscrit à SCIZ peut l\'ouvrir' : 'Lien copié : seuls les membres de la coterie peuvent l\'ouvrir')"><v-icon :icon="mdiLinkVariant" /><v-tooltip activator="parent">Copier le lien de cette vue</v-tooltip></v-btn>
          <v-btn icon size="small" variant="text" aria-label="Copier l'image de la carte" @click="copieImage"><v-icon :icon="mdiImageOutline" /><v-tooltip activator="parent">Copier l'image</v-tooltip></v-btn>
          <v-btn icon size="small" :variant="calques ? 'tonal' : 'text'" aria-label="Calques" :aria-pressed="calques" @click="calques = !calques"><v-icon :icon="mdiLayersOutline" /><v-tooltip activator="parent">Calques : ranger ou masquer les annotations et la carte</v-tooltip></v-btn>
        </div>
        <div ref="toile" class="toile">
          <CarteCanvas ref="canvas" v-model:vue="vue" v-model:zones="zones" :cases="cases" :trous="cats.includes('danger') ? trous : VIDE" :moi="donnees?.moi || null" :heure="(!commune && donnees?.heure) || null" :marques="marques" :trajet="trajet" :choix="choix" :liens="liensChoix" class="fill-height" @choisir="choisir" @double="doubleClic" />
          <CarteCalques v-if="calques" :zones="zones" :choisie="canvas?.choisie" :annulable="canvas?.peutAnnuler" :retablissable="canvas?.peutRetablir" @annuler="canvas.reprend(true)" @retablir="canvas.reprend(false)" @choisir="(i) => canvas.choisitZone(i)" @masquer="masque" @ranger="rangeCalque" @supprimer="(i) => { zones = zones.filter((_, j) => j !== i) }" @effacer="effaceOuvert = true" @fermer="calques = false" :style="placeCalques" @pointerdown="saisitCalques" />
          <v-card v-if="choix && desktop" class="card-outlined detail" :style="place" @pointerdown="saisit"><CarteCase v-bind="detail" @fermer="choix = null" @marquer="ouvreDiplo" @chasser="(p) => { proie = p }" @trajet="poseTrajet" @zoom="approche" @aller="allerA" @montrer="va" @resultats="choix = resultats" /></v-card>
        </div>
        <div class="text-body-small text-medium-emphasis mt-2">
          <template v-if="donnees?.partiel">Alentours affichés, le reste de la carte se charge…</template>
          <template v-else-if="donnees && commune">Monstres vus par les inscrits, au jour près, chargés à {{ donnees.heure.slice(11, 16).replace(':', 'h') }}. Niveaux du bestiaire.</template>
          <template v-else-if="donnees && !donnees.partagent">Aucun membre ne partage sa vue dans cette coterie : seuls les lieux sont affichés.</template>
          <template v-else-if="donnees">{{ coterieId ? `Vue de ${donnees.partagent} membre${donnees.partagent > 1 ? 's' : ''}` : 'Vue de tous les inscrits' }}, chargée à {{ donnees.heure.slice(11, 16).replace(':', 'h') }}. Plus un élément est pâle, plus il a été vu il y a longtemps. <v-icon :icon="mdiGhost" size="14" /> Fantôme : plus visible, dessiné là où on l'a vu la dernière fois (parti, ou caché).</template>
          <template v-else>Chargement de la carte…</template>
        </div>
      </div>
    </div>

    <v-bottom-sheet v-if="!desktop" :model-value="!!choix" scrollable @update:model-value="choix = null">
      <v-card v-if="choix" class="detail-mobile"><CarteCase v-bind="detail" @fermer="choix = null" @marquer="ouvreDiplo" @chasser="(p) => { proie = p }" @trajet="poseTrajet" @zoom="approche" @aller="allerA" @montrer="va" @resultats="choix = resultats" /></v-card>
    </v-bottom-sheet>
    <!-- Résultats du filtre, ou éléments de la diplomatie en vue : un clic montre l'élément sur la carte -->
    <v-dialog :model-value="!!fenetre" max-width="560" scrollable @update:model-value="fenetre = null">
      <v-card class="card-outlined">
        <v-card-title class="pt-4 d-flex align-center">{{ fenetre === 'diplo' ? 'Diplomatie : en vue' : 'Résultats du filtre' }}<v-spacer /><v-btn icon variant="text" size="small" aria-label="Fermer" @click="fenetre = null"><v-icon :icon="mdiClose" /></v-btn></v-card-title>
        <v-card-text>
          <div class="text-body-small text-medium-emphasis mb-2">{{ fmt(lignesListe.length) }} élément{{ lignesListe.length > 1 ? 's' : '' }}{{ lignesListe.length > LISTE_MAX ? ` (les ${LISTE_MAX} premiers)` : '' }}, du plus proche au plus loin {{ donnees?.moi ? 'de votre trõll' : 'du centre' }}</div>
          <!-- Texte sélectionnable (copier-coller) : un clic sans sélection montre l'élément -->
          <div v-for="{ e, l } in lignesListe.slice(0, LISTE_MAX)" :key="e.genre + e.id" role="button" tabindex="0" class="trouve copiable" @click="choisitLigne(e)" @keydown.enter="fenetre = null; montre(e)">
            <span v-if="l" class="marque" :style="{ borderColor: STATUTS[l.statut].color }" :class="l.statut" :title="STATUTS[l.statut].label" /><v-icon v-if="e.fantome" :icon="mdiGhost" size="14" :color="couleurDe(e)" :title="'Plus visible, vu ici ' + vuParLe(donnees.heure, e)" /><span v-else-if="!l" class="pastille" :style="{ background: couleurDe(e) }" />
            <span class="text-truncate flex-grow-1">{{ e.nom }}<template v-if="e.age"> [{{ e.age }}]</template><template v-if="e.id"> ({{ e.id }})</template></span><span class="pos">{{ e.x }}/{{ e.y }}/{{ e.n }}</span>
          </div>
        </v-card-text>
        <v-card-actions><v-spacer /><v-btn variant="text" :prepend-icon="mdiContentCopy" @click="copieListe">Copier la liste</v-btn></v-card-actions>
      </v-card>
    </v-dialog>
    <ConfirmDialog v-model="effaceOuvert" title="Effacer les annotations ?" :text="zones.length > 2 ? `Les ${zones.length - 1} zones et flèches de la carte seront effacées.` : 'La zone ou la flèche de la carte sera effacée.'" confirm="Effacer" @confirm="zones = zones.filter((z) => z.carte); effaceOuvert = false" />
    <ProiesDialog v-if="donnees?.chasse && coterieId > 0" :coterie-id="coterieId" :proie="proie" @fermer="proie = null" />
    <DiplomatieDialog v-if="donnees && coterieId > 0" v-model="diploOuverte" :coterie-id="coterieId" :lignes="donnees.diplomatie" :admin="donnees.admin" :depart="diploDepart" @change="(l) => { donnees = { ...donnees, diplomatie: l } }" />
  </div>
</template>

<script>
const dernieres = new Map()   // dernière carte lue, gardée quand on quitte la page ('trõll/coterie/jours' vers la réponse)
</script>

<script setup>
// Carte 2D de la coterie. La position, le zoom, la profondeur et la recherche sont dans l'adresse : le lien se partage.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { useDisplay } from 'vuetify'
import { VBottomSheet } from 'vuetify/components'
import { mdiContentCopy, mdiCheckboxBlankOutline, mdiCheckboxMarked, mdiClose, mdiCrosshairsGps, mdiGhost, mdiImageOutline, mdiLayersOutline, mdiLinkVariant, mdiLock, mdiMapMarkerOffOutline, mdiRefresh, mdiTune } from '@mdi/js'
import CarteCalques from '../components/CarteCalques.vue'
import CarteCanvas from '../components/CarteCanvas.vue'
import CarteCase from '../components/CarteCase.vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import ProiesDialog from '../components/ProiesDialog.vue'
import DiplomatieDialog from '../components/DiplomatieDialog.vue'
import CoterieSelect from '../components/CoterieSelect.vue'
import TrajetPanel from '../components/TrajetPanel.vue'
import { getCarte, getCarteLieux } from '../lib/api'
import { garde, relit } from '../lib/reserve'
import { avecCarte, depuisLien, fusionne, versLien } from '../lib/zones'
import { CAT, CATEGORIES, COMMUNES, COULEUR_COTERIE, N_MIN, STATUTS, appliqueStatuts, VUE_DEPART, VUE_MAX, vuParLe, chercheDans, cle, couleurDe, diplomate, elementsCoterie, elementsLieux, filtre, lieuCommun, parCase, plat, trousDe } from '../lib/carte'
import { COMMUNE, allMemberCoteries, loadGroups } from '../lib/coteries'
import { copyText, notify } from '../lib/notify'
import { prefs, read } from '../lib/prefs'
import { apercu, reglagesApercu, session, zonesApercu } from '../lib/session'
import { terrain } from '../lib/trajet'

const VIDE = new Map()
const route = useRoute()
const router = useRouter()
const { mdAndUp: desktop } = useDisplay()
const fmt = (v) => v.toLocaleString('fr-FR')
const nombre = (v, d) => (v === undefined || v === null || v === '' || Number.isNaN(Number(v)) ? d : Number(v))

const q = route.query
const coterieId = computed(() => (route.params.id === 'communautaire' ? COMMUNE.id : route.params.id ? Number(route.params.id) : null))
const commune = computed(() => coterieId.value === COMMUNE.id)
const vue = ref({ x: nombre(q.x, 0), y: nombre(q.y, 0), z: Math.min(VUE_MAX, Math.max(8, nombre(q.z, VUE_DEPART))) })

// --- Réglages --- Un lien (il a toujours un zoom) les porte tous : ce qu'il ne dit pas est au réglage d'origine.
// Sans lien, on reprend ceux du dernier passage de ce trõll, les mêmes pour toutes ses coteries.
const CLE = 'sciz.carte.' + session.user?.id
const liste_ = (t) => t.split(',').filter(Boolean)
// Ancienne recherche en un seul champ, avec son bouton ET / OU : un critère, ou un par mot
const anciens = (t, ou) => (t ? (ou ? t.split(/\s+/).filter(Boolean) : [t]) : [])
const ORIGINE = { n: [N_MIN, 0], criteres: [], figees: [], jours: 7, nivMin: '', nivMax: '', familles: [], cats: CATEGORIES.filter((c) => !c.off).map((c) => c.key), trajet: { de: true, tgv: true, budget: '' } }
// Une catégorie ajoutée depuis le dernier passage prend son réglage d'origine (la première fut « uniques »)
const gardes = () => {
  const r = apercu ? reglagesApercu : read(CLE, {})
  const connues = r.connues || CATEGORIES.map((c) => c.key).filter((k) => k !== 'uniques')
  return r.cats ? { ...r, criteres: r.criteres || anciens(r.recherche, r.ou), cats: [...r.cats, ...ORIGINE.cats.filter((k) => !connues.includes(k))] } : r
}
const reglages = { ...ORIGINE, ...(q.z === undefined ? gardes() : {
  n: [nombre(q.n0, N_MIN), nombre(q.n1, 0)].sort((a, b) => a - b),
  criteres: q.ou === '1' ? anciens(q.q, true) : [].concat(q.q || []),
  ...(typeof q.fg === 'string' ? { figees: liste_(q.fg) } : {}),
  jours: Number(q.j),
  nivMin: q.niv0 ?? '',
  nivMax: q.niv1 ?? '',
  ...(q.f ? { familles: liste_(q.f) } : {}),
  ...(typeof q.c === 'string' ? { cats: liste_(q.c) } : {}),
  ...(typeof q.t === 'string' ? { trajet: { de: q.t.includes('d'), tgv: q.t.includes('t'), budget: q.gg ?? '' } } : {}),
}) }
const n = ref(reglages.n)
// Filtre : chaque saisie validée (Entrée, ou quelques secondes sans taper) devient un critère, une bulle
const recherche = ref('')
const liste = ref(reglages.criteres.filter((c) => typeof c === 'string' && c.trim()))
function ajouteCritere () {
  clearTimeout(saisieEnCours)
  const t = recherche.value.trim()
  if (t && !liste.value.includes(t)) liste.value = [...liste.value, t]
  recherche.value = ''
}
let saisieEnCours = null
watch(recherche, (t) => { clearTimeout(saisieEnCours); if (t.trim()) saisieEnCours = setTimeout(ajouteCritere, 3000) })
const jours = ref([1, 7, 30].includes(reglages.jours) ? reglages.jours : 7)
const nivMin = ref(reglages.nivMin)
const nivMax = ref(reglages.nivMax)
const familles = ref(reglages.familles)
const cats = ref(reglages.cats.filter((c) => CAT[c]))
// Catégorie figée : affichée sans filtre. Une case passe de cachée à affichée, puis figée, puis cachée
const figees = ref(reglages.figees.filter((c) => CAT[c] && cats.value.includes(c)))
function bascule (k) {
  if (!cats.value.includes(k)) cats.value = [...cats.value, k]
  else if (!figees.value.includes(k)) figees.value = [...figees.value, k]
  else { cats.value = cats.value.filter((c) => c !== k); figees.value = figees.value.filter((c) => c !== k) }
}
const trajetOpts = ref({ ...ORIGINE.trajet, ...reglages.trajet })
// Enregistré seulement quand on change un réglage : ouvrir le lien d'un autre ne touche pas aux siens
watch([n, liste, figees, jours, nivMin, nivMax, familles, cats, trajetOpts], () => {
  const r = JSON.stringify({ n: n.value, criteres: liste.value, figees: figees.value, jours: jours.value, nivMin: nivMin.value ?? '', nivMax: nivMax.value ?? '', familles: familles.value, cats: cats.value, connues: CATEGORIES.map((c) => c.key), trajet: trajetOpts.value })
  if (apercu) window.parent.postMessage({ sciz_carte: r }, '*')
  else localStorage.setItem(CLE, r)
}, { deep: true })

// --- Données ---
const donnees = shallowRef(null)
const elements = shallowRef([])
const lieux = shallowRef({ els: [], trous: [] })
const erreur = ref('')
const chargement = ref(false)
let tour = 0
let centrer = q.x === undefined && q.y === undefined // sans position dans l'adresse : sur son trõll, sinon 0 / 0
function applique (d) {
  appliqueStatuts(d.statuts)
  donnees.value = d
  elements.value = elementsCoterie(d)
  if (centrer && d.moi && !vue.value.x && !vue.value.y) surMoi()
  centrer = false
}
async function charge () {
  if (coterieId.value === null) return
  const moi = ++tour
  const cle = [session.user?.id, coterieId.value, jours.value].join('/')
  const connue = dernieres.get(cle) || (apercu && !donnees.value ? await relit('coterie', cle) : null)
  if (moi !== tour) return
  if (connue && !donnees.value) applique(connue)   // de retour sur la page : la dernière carte tout de suite, la nouvelle dès qu'elle arrive
  chargement.value = true
  erreur.value = ''
  try {
    // Carte vide : d'abord ce qui sera à l'écran, puis tout le reste
    const cote = centrer ? PRES.value : vue.value.z
    if (!donnees.value && !commune.value && cote <= 30) {   // au-delà, presque aussi long que la carte entière
      const d = await getCarte(coterieId.value, jours.value, { pres: Math.ceil(cote) + 5, ...(centrer ? {} : { x: Math.round(vue.value.x), y: Math.round(vue.value.y) }) }).catch(() => null)
      if (moi !== tour) return
      if (d) { if (apercu) d.admin = false; applique(d) }
    }
    const d = await getCarte(coterieId.value, jours.value)
    if (apercu) d.admin = false   // dans le jeu, la carte se lit seulement (sauf les échos de chasse)
    if (moi !== tour) return
    dernieres.clear(); dernieres.set(cle, d)
    if (apercu) garde('coterie', cle, d)   // avant l'affichage, qui peut compléter la réponse
    applique(d)
  } catch (e) {
    if (moi !== tour) return
    erreur.value = e.status === 401 ? 'Cette carte est réservée aux membres de la coterie.' : e.message
    if (donnees.value) notify.error(erreur.value)
  } finally {
    if (moi === tour) chargement.value = false
  }
}
watch(coterieId, (id) => {
  if (id === null) { choix.value = null; if (route.name === 'carte') parDefaut(); return } // null aussi quand on quitte la page
  donnees.value = null; elements.value = []; choix.value = null; trajet.value = null
  if (allMemberCoteries().some((c) => c.id === id)) prefs.coterieId = id
  charge()
})
watch(jours, charge)

async function chargeLieux () {
  const montre = (d) => { lieux.value = { els: elementsLieux(d), trous: d.trous } }
  const connus = apercu ? await relit('lieux', '') : null
  if (connus) { montre(connus); lieuxFinis.value = true }
  const d = await getCarteLieux()
  if (apercu) garde('lieux', '', d)
  montre(d)
}

onMounted(async () => {
  chargeLieux().catch((e) => notify.error('Lieux indisponibles : ' + e.message)).finally(() => { lieuxFinis.value = true })
  if (!apercu) try { await loadGroups() } catch (e) { if (coterieId.value === null) { erreur.value = e.message; return } }
  if (coterieId.value !== null) charge()
  else parDefaut()
})
// Adresse sans coterie (menu) : la dernière consultée
function parDefaut () {
  const liste = allMemberCoteries()
  const id = (liste.find((c) => c.id === prefs.coterieId) || liste[0])?.id
  if (id !== undefined) router.replace({ path: '/carte/' + id, query: route.query })
  else erreur.value = 'Vous n\'êtes membre d\'aucune coterie.'
}

// --- Filtres ---
// Portails créés par la coterie, et leurs sorties : leur propre couleur
const lieuxVus = computed(() => {
  if (commune.value) return lieux.value.els.filter(lieuCommun)
  const l = donnees.value?.liens || []
  if (!l.length) return lieux.value.els
  const ids = new Set(l.map((p) => p[6])); const sorties = new Set(l.map((p) => `${p[3]}/${p[4]}/${p[5]}`))
  const els = lieux.value.els.map((e) => (e.cat === 'portails' && (ids.has(e.id) || (/^Sortie/.test(e.nom) && sorties.has(`${e.x}/${e.y}/${e.n}`))) ? { ...e, coterie: true } : e))
  // Sortie d'un portail de la coterie pas encore vue dans une vue : on la montre quand même, à la coterie seule (son vrai numéro est inconnu)
  const vues = new Set(els.filter((e) => /^Sortie/.test(e.nom)).map((e) => `${e.x}/${e.y}/${e.n}`))
  return els.concat(l.filter((p) => !vues.has(`${p[3]}/${p[4]}/${p[5]}`)).map((p) => ({ genre: 'lieux', cat: 'portails', id: -p[6], nom: 'Sortie de Portail', x: p[3], y: p[4], n: p[5], vu: 0, coterie: true, cherche: plat('Sortie de Portail ' + p[6]) })))
})
const tous = computed(() => elements.value.concat(lieuxVus.value))
const categories = computed(() => (commune.value ? CATEGORIES.filter((c) => COMMUNES.includes(c.key)).map((c) => (c.key === 'portails' ? { ...c, label: 'Gares T.G.V., téléporteurs' } : c)) : CATEGORIES))
const toutN = computed(() => n.value[0] <= N_MIN && n.value[1] >= 0)
// La saisie en cours compte déjà, comme un critère de plus
const criteres = computed(() => ({ n: n.value, criteres: [...liste.value, recherche.value], figees: new Set(figees.value), nivMin: nombre(nivMin.value, null), nivMax: nombre(nivMax.value, null), familles: familles.value }))
const filtres = computed(() => tous.value.filter(filtre({ ...criteres.value, cats: new Set(cats.value) })))
// Mon trõll reste sur la carte quels que soient les filtres, sans entrer pour autant dans les résultats du filtre
// Toujours affichés, quels que soient les filtres : soi-même, ce qui est au départ et à l'arrivée du trajet, et l'élément qu'on a cherché
const vise = computed(() => choix.value?.element || null)
const affiches = computed(() => {
  const moi = elements.value.find((e) => e.genre === 'trolls' && e.id === session.user?.id)
  const et = trajet.value?.etapes
  const bouts = et?.length ? [et[0].de, et.at(-1).a] : []
  const v = vise.value
  const enPlus = [moi, v && tous.value.find((e) => e.genre === v.genre && e.id === v.id), ...tous.value.filter((e) => bouts.some((p) => p.x === e.x && p.y === e.y && p.n === e.n))]
  const deja = new Set(filtres.value)
  const ajout = [...new Set(enPlus)].filter((e) => e && !deja.has(e))
  return ajout.length ? [...filtres.value, ...ajout] : filtres.value
})
const cases = computed(() => parCase(affiches.value))
const comptes = computed(() => {
  const garde = filtre({ ...criteres.value, cats: new Set(CATEGORIES.map((c) => c.key)) })
  const out = {}
  for (const e of tous.value) if (garde(e)) out[e.cat] = (out[e.cat] || 0) + 1
  return out
})
const trous = computed(() => trousDe(lieux.value.trous, n.value))
const toutesFamilles = computed(() => [...new Set(elements.value.map((e) => e.famille).filter(Boolean))].sort())
const trouves = computed(() => {
  const c = criteres.value
  const cherche = c.criteres.some((t) => t.trim())
  if (!cherche && c.nivMin === null && c.nivMax === null && !c.familles.length) return null
  const loin = distance()
  // Les catégories figées ne passent aucun filtre : elles n'entrent pas dans les résultats
  const l = filtres.value.filter((e) => !c.figees.has(e.cat) && (cherche || ['monstres', 'uniques'].includes(e.cat)))
  return [...l].sort((a, b) => loin(a) - loin(b))
})

// Distance depuis son propre trõll, sinon depuis le centre de la carte
function distance () {
  const moi = donnees.value?.moi
  const o = moi || vue.value
  return (e) => Math.max(Math.abs(e.x - o.x), Math.abs(e.y - o.y)) + (moi ? Math.abs(e.n - moi.n) : 0)
}

// --- Diplomatie --- la liste montre tous ceux en vue, quels que soient les filtres ; la carte, ceux qui les passent
const diplo = computed(() => diplomate(donnees.value?.diplomatie || []))
const surveilles = computed(() => {
  if (!donnees.value?.diplomatie.length) return []
  const loin = distance()
  return elements.value.map((e) => ({ e, l: diplo.value(e) })).filter((s) => s.l).sort((a, b) => STATUTS[a.l.statut].rang - STATUTS[b.l.statut].rang || loin(a.e) - loin(b.e))
})
const enVue = computed(() => surveilles.value.filter((s) => !s.e.fantome).length)
const marques = computed(() => {
  const out = new Map()
  if (!surveilles.value.length) return out
  const visibles = new Set(filtres.value)
  for (const { e, l } of surveilles.value) if (visibles.has(e) && !out.has(cle(e.x, e.y))) out.set(cle(e.x, e.y), l.statut) // le plus urgent de la case
  return out
})
const diploOuverte = ref(false)
const proie = ref(null)   // { id, nom } de l'écho de chasse en cours
// Fenêtre de liste : 'trouves' (filtre) ou 'diplo' (diplomatie en vue)
const fenetre = ref(null)

// Largeur du panneau sur grand écran : la poignée à sa droite se tire, la largeur est gardée
const CLE_LARGEUR = 'sciz.carte.largeur'
const borneLargeur = (l) => Math.round(Math.max(220, Math.min(560, l)))
const largeur = ref(borneLargeur(Number(localStorage.getItem(CLE_LARGEUR)) || 262))
watch(largeur, (l) => localStorage.setItem(CLE_LARGEUR, l))
function tireLargeur (e) {
  const poignee = e.currentTarget
  const depart = largeur.value - e.clientX
  poignee.setPointerCapture(e.pointerId)
  const bouge = (m) => { largeur.value = borneLargeur(depart + m.clientX) }
  poignee.addEventListener('pointermove', bouge)
  poignee.addEventListener('lostpointercapture', () => poignee.removeEventListener('pointermove', bouge), { once: true })
}
const LISTE_MAX = 300
function choisitLigne (e) {
  if (window.getSelection()?.toString()) return   // l'utilisateur sélectionne du texte
  fenetre.value = null; montre(e)
}
async function copieListe () {
  const t = lignesListe.value.map(({ e }) => `${e.nom}${e.age ? ` [${e.age}]` : ''}${e.id ? ` (${e.id})` : ''} ${e.x}/${e.y}/${e.n}${e.fantome ? ` plus visible, vu ${vuParLe(donnees.value.heure, e)}` : ''}`).join('\n')
  await copyText(t, fmt(lignesListe.value.length) + ' lignes copiées')
}
const lignesListe = computed(() => (fenetre.value === 'diplo' ? surveilles.value : fenetre.value === 'trouves' ? (trouves.value || []).map((e) => ({ e, l: null })) : []))
const diploDepart = ref(null)
function ouvreDiplo (depart) { diploDepart.value = depart; diploOuverte.value = true }

// --- Trajet ---
const trajetDe = ref(q.de || '')
// Zones et flèches (clic droit sur la carte) : gardées sur ce navigateur, celles d'un lien partagé s'y ajoutent
const zones = ref(avecCarte(depuisLien(apercu ? zonesApercu : JSON.stringify(read(CLE + '.zones', [])))))
const effaceOuvert = ref(false)
const calques = ref(false) // la liste des annotations est ouverte
/** Masque ou affiche un calque, ou toutes les annotations (i null) */
function masque (i) {
  if (canvas.value.choisie !== null && (i === null || i === canvas.value.choisie)) canvas.value.valideZone()
  const cache = zones.value.some((z) => !z.cache && !z.carte)
  zones.value = zones.value.map((z, j) => (i === null ? (z.carte ? z : { ...z, cache }) : i === j ? { ...z, cache: !z.cache } : z))
}
function rangeCalque (de, vers) {
  const l = [...zones.value]
  l.splice(vers, 0, ...l.splice(de, 1))
  zones.value = l
}
function gardeZones () {
  const z = versLien(zones.value)
  if (apercu) window.parent.postMessage({ sciz_zones: z }, '*')
  else localStorage.setItem(CLE + '.zones', z)
}
watch(zones, gardeZones)
if (q.zn) zones.value = fusionne(zones.value, depuisLien(q.zn))
const trajetVers = ref(q.vers || '')
const trajet = shallowRef(null)
const blocTrajet = ref(null)
// Tout ce que la coterie connaît compte, même caché par les filtres ; au-delà d'un jour, on ne sait plus si la case est occupée
const leTerrain = () => terrain(elements.value.filter((e) => ['trolls', 'monstres'].includes(e.genre) && e.vu < 1440 && !e.fantome && e.id !== session.user?.id),
  tous.value.filter((e) => CAT[e.cat].danger), lieux.value.trous)
function traceTrajet (t, cadre) {
  trajet.value = t
  const origine = pose
  if (t || cadre) pose = ''
  if (!t && cadre && origine === 'double') notify.info('Aucun chemin trouvé')
  if (!t?.etapes.length || origine === 'double' || !(cadre || origine)) return // double clic : les cases sont sous les yeux, la carte ne bouge pas
  const p = t.etapes.flatMap((e) => [e.de, e.a])
  const [x0, x1, y0, y1] = [Math.min(...p.map((e) => e.x)), Math.max(...p.map((e) => e.x)), Math.min(...p.map((e) => e.y)), Math.max(...p.map((e) => e.y))]
  vue.value = { x: (x0 + x1) / 2, y: (y0 + y1) / 2, z: Math.min(VUE_MAX, Math.max(14, 1.1 * Math.max(x1 - x0, y1 - y0) + 4)) }
  if (origine) tiroir.value = false // choisi sur la carte : on y revient
}
let pose = '' // trajet complété depuis la carte : 'fenetre' de la case ou 'double' clic
let dernier = ''
function remplit (bout, p) {
  dernier = bout
  ;(bout === 'depart' ? trajetDe : trajetVers).value = `${p.x} / ${p.y} / ${p.n || 0}`
  if (bout === 'arrivee' && !trajetDe.value && donnees.value?.moi) trajetDe.value = `${donnees.value.moi.x} / ${donnees.value.moi.y} / ${donnees.value.moi.n}`
  choix.value = null
  return !!(trajetDe.value && trajetVers.value)
}
// Double clic : l'arrivée, puis le départ, puis l'arrivée…
function doubleClic (c) {
  const bout = trajetVers.value && dernier === 'arrivee' ? 'depart' : 'arrivee'
  pose = remplit(bout, { ...c, n: cases.value.get(cle(c.x, c.y))?.els[0]?.n ?? fond.value }) ? 'double' : ''
  if (!pose) notify.info('Arrivée choisie. Double-cliquez sur une autre case pour le départ.')
}
async function poseTrajet (bout, p) {
  pose = remplit(bout, p) ? 'fenetre' : ''
  tiroir.value = true
  await new Promise((r) => setTimeout(r, 60)) // le tiroir mobile se monte
  if (blocTrajet.value) blocTrajet.value.open = true
}
const lieuxFinis = ref(false) // chargés, ou en erreur
const pret = computed(() => !!donnees.value && !donnees.value.partiel && lieuxFinis.value)

// --- Case ou tas choisi ---
const PRES = computed(() => (apercu ? 11 : desktop.value ? 22 : 14)) // assez près pour voir chaque case ; plus encore dans le jeu
if (apercu && q.z === undefined) vue.value.z = PRES.value   // carte intégrée au jeu : ouverte sur le trõll
const surMoi = () => { vue.value = { x: donnees.value.moi.x, y: donnees.value.moi.y, z: Math.min(vue.value.z, PRES.value) } }
function approche () {
  const l = detail.value.els
  const [x0, x1, y0, y1] = [Math.min(...l.map((e) => e.x)), Math.max(...l.map((e) => e.x)), Math.min(...l.map((e) => e.y)), Math.max(...l.map((e) => e.y))]
  vue.value = { x: (x0 + x1) / 2, y: (y0 + y1) / 2, z: Math.min(vue.value.z / 1.5, Math.max(PRES.value, 1.1 * Math.max(x1 - x0, y1 - y0) + 3)) }
  choix.value = null
}
const choix = ref(null)
// Recliquer sur la case (ou le tas) déjà choisie la désélectionne
const choisir = (c) => { resultats.value = null; choix.value = choix.value && !choix.value.element && choix.value.x === c.x && choix.value.y === c.y && !!choix.value.cases === !!c.cases ? null : c }
const fond = computed(() => (n.value[0] === n.value[1] ? n.value[0] : donnees.value?.moi?.n ?? 0)) // profondeur proposée pour une case vide
const detail = computed(() => {
  const c = choix.value
  if (c.recherche) return { diplo: diplo.value, chasse: !!donnees.value?.chasse && coterieId.value > 0, heure: donnees.value?.heure || '', coterieId: coterieId.value, choix: c, els: c.els }
  if (c.cases) {
    const cles = new Set(c.cases)
    return { diplo: diplo.value, chasse: !!donnees.value?.chasse && coterieId.value > 0, admin: !!donnees.value?.admin, heure: donnees.value?.heure || '', coterieId: coterieId.value, choix: c, els: affiches.value.filter((e) => !CAT[e.cat].danger && cles.has(cle(e.x, e.y))) }
  }
  const k = cle(c.x, c.y)
  return { diplo: diplo.value, chasse: !!donnees.value?.chasse && coterieId.value > 0, admin: !!donnees.value?.admin, heure: donnees.value?.heure || '', coterieId: coterieId.value, choix: choix.value, retour: !!resultats.value && !!c.element, els: cases.value.get(k)?.els || [], trous: (cats.value.includes('danger') && trous.value.get(k)) || null, fond: fond.value }
})
function effaceRecherche () { recherche.value = ''; liste.value = []; nivMin.value = ''; nivMax.value = ''; familles.value = [] }

// Fenêtre de la case, liste des calques : on les tire par leur en-tête, elles restent dans la carte et gardent leur place d'une fois à l'autre
const toile = ref(null)
const coin = ref(null)
const coinCalques = ref(null)
const placeDe = (coin) => computed(() => coin.value && { left: `min(${coin.value.x}px, calc(100% - 292px))`, top: `min(${coin.value.y}px, calc(100% - 140px))`, right: 'auto', maxHeight: `max(132px, calc(100% - ${coin.value.y + 8}px))` })
const place = placeDe(coin)
const placeCalques = placeDe(coinCalques)
const saisit = (e) => tireFenetre(e, coin)
const saisitCalques = (e) => tireFenetre(e, coinCalques)
function tireFenetre (e, coin) {
  if (e.button || !e.target.closest('.tete') || e.target.closest('button, a, input')) return
  e.preventDefault()
  const carte = e.currentTarget
  const [c, t] = [carte.getBoundingClientRect(), toile.value.getBoundingClientRect()]
  const borne = (v, max) => Math.max(0, Math.min(v, max))
  const bouge = (m) => { coin.value = { x: borne(c.left - t.left + m.clientX - e.clientX, t.width - c.width), y: borne(c.top - t.top + m.clientY - e.clientY, t.height - c.height - 8) } }
  carte.setPointerCapture(e.pointerId)
  carte.addEventListener('pointermove', bouge)
  carte.addEventListener('lostpointercapture', () => carte.removeEventListener('pointermove', bouge), { once: true })
}
// --- Recherche --- tout ce qui est connu, même hors filtre : un seul élément, on y va ; plusieurs, la liste dans la fenêtre de case
const cible = ref('')
const resultats = shallowRef(null)
function cherche () {
  const texte = cible.value.trim()
  if (!texte) return
  const loin = distance()
  const l = chercheDans(tous.value, texte).sort((a, b) => loin(a) - loin(b))
  resultats.value = null
  if (l.length === 1) return va(l[0])
  tiroir.value = false
  choix.value = resultats.value = { recherche: texte, cases: [], total: l.length, els: l.slice(0, LISTE_MAX) }
}
/** Choisit la case d'un élément sans toucher aux filtres ; la carte ne bouge que si la case n'est pas sous les yeux */
async function va (e) {
  tiroir.value = false
  choix.value = { x: e.x, y: e.y, element: e }
  await nextTick()
  if (!canvas.value.voit(e.x, e.y, toile.value.querySelector('.detail')?.getBoundingClientRect())) vue.value = { ...vue.value, x: e.x, y: e.y }
}
function montre (e) {
  tiroir.value = false; resultats.value = null
  if (!affiches.value.includes(e)) { // caché par les filtres : on les enlève pour le montrer
    effaceRecherche(); n.value = [N_MIN, 0]
    if (!cats.value.includes(e.cat)) cats.value = [...cats.value, e.cat]
  }
  vue.value = { x: e.x, y: e.y, z: Math.min(vue.value.z, PRES.value) }
  choix.value = { x: e.x, y: e.y, element: e }
}

// --- Barre d'outils ---
const tiroir = ref(false)
const saisie = ref('')
// 5 niveaux autour de mon trõll ; un nouveau clic en ajoute 5 de chaque côté
function autourDeMoi () {
  const m = donnees.value.moi.n
  const de = (k) => [Math.max(N_MIN, m - 5 * k), Math.min(0, m + 5 * k)]
  const k = Array.from({ length: 30 }, (_, i) => i + 1).find((i) => de(i)[0] === n.value[0] && de(i)[1] === n.value[1])
  // Déjà sur toute la profondeur : on repart à ±5
  n.value = de(k && !(n.value[0] === N_MIN && n.value[1] === 0) ? k + 1 : 1)
}
// Autre bout d'un portail : la carte s'y centre et choisit sa case, à une profondeur qui la montre
function allerA (p) {
  if (p.n < n.value[0] || p.n > n.value[1]) n.value = [N_MIN, 0]
  vue.value = { ...vue.value, x: p.x, y: p.y }
  choix.value = { x: p.x, y: p.y }
}
// Portails de la coterie qui partent de la case choisie ou y arrivent
const liensChoix = computed(() => {
  const c = choix.value
  if (!c || !donnees.value?.liens) return []
  const cles = new Set(c.cases || [cle(c.x, c.y)])
  return donnees.value.liens.filter(([x, y, , xd, yd]) => cles.has(cle(x, y)) || cles.has(cle(xd, yd)))
})
function aller () {
  const m = saisie.value.match(/-?\d+/g)
  if (!m || m.length < 2) return notify.error('Écrivez deux nombres, par exemple 12 / -34')
  const [x, y] = m.map(Number)
  vue.value = { ...vue.value, x, y }
  choix.value = { x, y }
}
const canvas = ref(null)
async function copieImage () {
  const nom = allMemberCoteries().find((c) => c.id === coterieId.value)?.nom || (commune.value ? COMMUNE.nom : 'coterie')
  const png = canvas.value.png(`SCIZ | ${nom} | centre ${Math.round(vue.value.x)} / ${Math.round(vue.value.y)} | ${toutN.value ? 'toutes profondeurs' : `N ${n.value[1]} à ${n.value[0]}`} | ${new Date().toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })}`)
  try {
    await navigator.clipboard.write([new ClipboardItem({ 'image/png': png })]) // la promesse telle quelle : Safari l'exige
    notify.success('Image copiée')
  } catch {
    // Navigateur sans copie d'image : on la télécharge
    const a = document.createElement('a')
    a.href = URL.createObjectURL(await png)
    a.download = 'carte-sciz.png'
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 1000)
    notify.info('Copie impossible ici : image téléchargée')
  }
}

// --- Adresse ---
function adresse () {
  const o = { x: Math.round(vue.value.x), y: Math.round(vue.value.y), z: Math.round(vue.value.z) }
  if (!toutN.value) { o.n0 = n.value[0]; o.n1 = n.value[1] }
  if (liste.value.length) o.q = liste.value
  if (figees.value.length) o.fg = figees.value.join(',')
  if (familles.value.length) o.f = familles.value.join(',')
  if (String([...cats.value].sort()) !== String([...ORIGINE.cats].sort())) o.c = cats.value.join(',')
  if (trajetDe.value) o.de = trajetDe.value
  if (trajetVers.value) o.vers = trajetVers.value
  if (trajetDe.value || trajetVers.value) {
    const t = trajetOpts.value
    o.t = (t.de ? 'd' : '') + (t.tgv ? 't' : '')
    if (t.budget) o.gg = t.budget
  }
  if (jours.value !== 7) o.j = jours.value
  if (nivMin.value !== '' && nivMin.value !== null) o.niv0 = nivMin.value
  if (nivMax.value !== '' && nivMax.value !== null) o.niv1 = nivMax.value
  return { path: route.path, query: o }
}
// Les zones ne vont pas dans l'adresse affichée, seulement dans le lien copié ; les masquées n'y vont pas
const lien = () => { const a = adresse(); const l = zones.value.filter((z) => !z.cache); if (l.some((z) => !z.carte)) a.query.zn = versLien(l); return location.origin + router.resolve(a).href }
let attente = null
watch([vue, n, liste, figees, jours, nivMin, nivMax, familles, cats, trajetOpts, trajetDe, trajetVers], () => {
  clearTimeout(attente)
  attente = setTimeout(() => router.replace(adresse()), 400)
}, { deep: true })
if (q.zn) router.replace(adresse()) // zones d'un lien partagé : reprises plus haut, retirées de l'adresse
onBeforeRouteLeave(() => clearTimeout(attente)) // sinon la mise à jour de l'adresse annulerait le départ vers une autre page
onBeforeUnmount(() => { clearTimeout(attente); clearTimeout(saisieEnCours); tour++ })
</script>

<style scoped>
.page.vue-carte { max-width: none; }
.head { display: flex; align-items: flex-end; gap: 16px; margin-bottom: 20px; }
.head-select { flex: 0 1 340px; }
.plan { display: grid; grid-template-columns: 262px minmax(0, 1fr); gap: 16px; align-items: start; }
/* block : dans le tiroir mobile, la carte est une colonne flex qui écrasait son contenu */
.reglages { position: relative; }
.poignee { position: absolute; top: 0; right: -12px; bottom: 0; z-index: 1; width: 8px; border-radius: 4px; cursor: col-resize; touch-action: none; }
.poignee:hover, .poignee:focus-visible { background: rgba(var(--v-theme-primary), 0.25); outline: none; }
.reglages-carte { display: block; max-height: calc(100vh - 150px); overflow-y: auto; }
.barre { display: flex; align-items: center; gap: 6px; margin-bottom: 8px; flex-wrap: wrap; }
.aller { display: flex; align-items: center; }
.aller input { width: 84px; padding: 4px 8px; font-size: 0.84rem; border: thin solid rgba(var(--v-border-color), 0.4); border-radius: 8px; color: inherit; background: transparent; }
.toile { position: relative; height: max(420px, calc(100vh - 245px)); }
.detail { position: absolute; top: 34px; right: 12px; width: 280px; max-height: calc(100% - 130px); z-index: 3; }
.detail, .detail-mobile { display: flex; flex-direction: column; }
.detail :deep(.tete) { cursor: move; touch-action: none; user-select: none; }
.detail-mobile { max-height: 70vh; }
/* le contenu d'un <details> n'hérite pas du box-sizing général */
details :deep(*) { box-sizing: border-box; }
details summary { cursor: pointer; }
.efface { float: right; }
.rang { display: flex; align-items: center; gap: 6px; font-size: 0.8rem; }
.valeur { font-weight: 600; white-space: nowrap; text-align: right; }
.reglages-carte :deep(.champ) { min-width: 0; height: 28px; padding: 0 8px; font-size: 0.82rem; color: inherit; background: transparent; border: thin solid rgba(var(--v-border-color), 0.4); border-radius: 7px; }
.reglages-carte :deep(.champ:focus-visible) { outline: 2px solid rgb(var(--v-theme-primary)); outline-offset: -1px; }
.champ.large { width: 100%; }
.bulles { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
.bulles .ou { font-size: 0.72rem; opacity: 0.6; }
.champ.court { width: 56px; padding-right: 2px; }
.fin { min-width: 0; --v-input-control-height: 28px; }
.fin :deep(.v-field) { font-size: 0.82rem; border-radius: 7px; --v-field-padding-start: 8px; --v-field-padding-end: 4px; }
.fin :deep(.v-field__input) { min-height: 28px; padding: 0 0 0 8px; flex-wrap: nowrap; align-items: center; }
.fin :deep(.v-field__input input) { align-self: center; padding: 0 0 0 8px; }
.fin :deep(.v-field__append-inner) { padding-top: 0; align-items: center; }
.curseur { margin-inline: 4px; --v-input-control-height: 24px; }
.durees { height: 24px; }
.categorie { display: flex; align-items: center; gap: 8px; width: 100%; padding: 2px 0; font-size: 0.82rem; line-height: 1.3; text-align: left; color: inherit; background: none; border: 0; cursor: pointer; }
.pastille { flex: 0 0 12px; height: 12px; border-radius: 99px; }
.pastille.hachures { border-radius: 3px; background: repeating-linear-gradient(135deg, rgba(214, 40, 40, 0.9) 0 2px, rgba(214, 40, 40, 0.2) 2px 5px); }
.pastille.hachures.pieges { background: repeating-linear-gradient(45deg, #e8590c 0 1.5px, transparent 1.5px 4px), repeating-linear-gradient(135deg, #e8590c 0 1.5px, rgba(232, 89, 12, 0.2) 1.5px 4px); }
.dont { display: inline-flex; vertical-align: middle; align-items: center; gap: 5px; margin-left: 10px; font-size: 0.76rem; }
.compte { font-size: 0.78rem; opacity: 0.65; font-variant-numeric: tabular-nums; }
.trouves { max-height: 122px; overflow-y: auto; }
.copiable { user-select: text; cursor: pointer; }
.trouve { display: flex; align-items: center; gap: 8px; width: 100%; padding: 2px 4px; font-size: 0.8rem; text-align: left; border: 0; border-radius: 6px; background: none; color: inherit; }
.trouve:hover, .trouve:focus-visible { background: rgba(var(--v-theme-on-surface), 0.06); }
.marque { flex: 0 0 11px; height: 11px; border: 2.5px solid; border-radius: 99px; }
.marque.surveille { border-style: dashed; }
.marque.ennemi { border-radius: 0; transform: rotate(45deg); }
.trouve .pos { font-size: 0.74rem; opacity: 0.7; white-space: nowrap; }
@media (max-width: 959px) {
  .head-select { flex: 1 1 auto; max-width: none; }
  .plan { grid-template-columns: minmax(0, 1fr); }
  .toile { height: max(340px, calc(100dvh - 330px)); }
}
/* Dans le jeu : la carte remplit exactement son cadre, sans barre de défilement (le panneau défile à la molette) */
:global(html:has(.vue-carte.apercu)) { overflow: hidden; }
.vue-carte.apercu { display: flex; flex-direction: column; height: 100vh; padding: 12px; }
.apercu .plan { flex: 1; min-height: 0; grid-template-rows: minmax(0, 1fr); align-items: stretch; }
.apercu .zone { display: flex; flex-direction: column; min-height: 0; }
.apercu .toile { flex: 1; height: auto; min-height: 0; }
.apercu .reglages { min-height: 0; }
.apercu .reglages-carte { max-height: 100%; scrollbar-width: none; }
</style>
