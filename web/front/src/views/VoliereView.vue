<template>
  <div class="page voliere">
    <!-- En-tête -->
    <div class="head">
      <div class="d-none d-md-block">
        <h1 class="page-title">Volière</h1>
        <div class="page-subtitle">Les notifications de votre coterie, de la plus récente à la plus ancienne.</div>
      </div>
      <v-spacer class="d-none d-md-flex" />
      <CoterieSelect v-model="coterieId" class="head-select" />
    </div>

    <!-- Barre d'outils -->
    <div class="toolbar">
      <v-text-field
        v-model="search"
        :prepend-inner-icon="mdiMagnify"
        placeholder="Rechercher (trõll, monstre, objet…)"
        hide-details
        clearable
        density="compact"
        class="toolbar-search"
        aria-label="Rechercher dans les notifications"
      />
      <NumeroField v-model="numero" class="toolbar-numero" />
      <v-menu v-model="dateMenu" :close-on-content-click="false" location="bottom end">
        <template #activator="{ props: p }">
          <v-btn v-if="desktop" v-bind="p" variant="outlined" :prepend-icon="mdiCalendarClock" :color="anchor ? 'primary' : undefined" class="toolbar-btn">
            {{ anchor ? 'Avant le ' + anchorLabel : 'Remonter le temps' }}
          </v-btn>
          <v-btn v-else v-bind="p" icon variant="text" :color="anchor ? 'primary' : undefined" aria-label="Remonter le temps">
            <v-icon :icon="mdiCalendarClock" />
          </v-btn>
        </template>
        <v-card class="pa-4 card-outlined" min-width="300">
          <div class="font-weight-medium mb-1">Afficher les notifications antérieures à…</div>
          <div class="text-body-small text-medium-emphasis mb-3">Heure de Paris</div>
          <v-text-field v-model="anchorInput" type="datetime-local" hide-details density="compact" class="mb-3" />
          <div class="d-flex ga-2">
            <v-btn v-if="anchor" variant="text" @click="setAnchor(null)">Revenir au présent</v-btn>
            <v-spacer />
            <v-btn color="primary" :disabled="!anchorInput" @click="setAnchor(anchorInput)">Afficher</v-btn>
          </div>
        </v-card>
      </v-menu>
      <v-btn icon variant="text" :aria-label="prefs.compact ? 'Affichage confortable' : 'Affichage compact'" @click="prefs.compact = !prefs.compact">
        <v-icon :icon="prefs.compact ? mdiViewAgendaOutline : mdiViewHeadline" />
        <v-tooltip activator="parent">{{ prefs.compact ? 'Affichage confortable' : 'Affichage compact' }}</v-tooltip>
      </v-btn>
      <v-btn icon variant="text" aria-label="Actualiser maintenant" :loading="refreshing" @click="reload">
        <v-icon :icon="mdiRefresh" />
        <v-tooltip activator="parent">Actualiser maintenant</v-tooltip>
      </v-btn>
      <v-menu location="bottom end">
        <template #activator="{ props: p }">
          <v-btn v-bind="p" icon variant="text" :aria-label="refreshLabel" :color="prefs.refreshSec ? 'primary' : undefined">
            <v-icon :icon="mdiTimerOutline" />
            <v-tooltip activator="parent">{{ refreshLabel }}</v-tooltip>
          </v-btn>
        </template>
        <v-list density="compact" class="card-outlined">
          <v-list-subheader>Actualisation automatique (page au premier plan)</v-list-subheader>
          <v-list-item v-for="o in REFRESH_OPTIONS" :key="o.sec" :title="o.label" :active="prefs.refreshSec === o.sec" @click="prefs.refreshSec = o.sec" />
        </v-list>
      </v-menu>
    </div>

    <v-autocomplete
      v-if="coterieId === TOUTES.id" v-model="parmi" :items="parmiListe" :item-title="(c) => `${c.nom} (${c.id})`" item-value="id"
      placeholder="Toutes les coteries" aria-label="Coterie à regarder" clearable hide-details density="compact" class="parmi mb-2"
    />

    <!-- Filtres par type -->
    <div class="filters-row">
      <v-chip-group v-model="prefs.eventFilters" multiple :column="desktop" class="filters" selected-class="filter-on">
        <v-chip v-for="t in EVENT_TYPES" :key="t.key" :value="t.key" variant="outlined" size="small" filter :color="t.color">
          {{ t.label }}
        </v-chip>
      </v-chip-group>
      <!-- Hors du groupe : sinon le groupe le sélectionne comme un filtre de plus -->
      <v-chip v-if="prefs.eventFilters.length" size="small" variant="text" :prepend-icon="mdiClose" class="show-all" @click="prefs.eventFilters = []">Tout afficher</v-chip>
    </div>

    <!-- Nouveaux événements -->
    <v-slide-y-transition>
      <div v-if="incoming.length" class="incoming">
        <v-btn color="primary" rounded="xl" :prepend-icon="mdiArrowUp" @click="mergeIncoming(true)">
          {{ incoming.length }} nouvelle{{ incoming.length > 1 ? 's' : '' }} chauve{{ incoming.length > 1 ? 's' : '' }}-souris
        </v-btn>
      </div>
    </v-slide-y-transition>

    <v-alert v-if="anchor" type="info" variant="tonal" density="compact" class="mb-3" :icon="mdiHistory">
      Notifications antérieures au {{ anchorLabel }}.
      <template #append>
        <v-btn size="small" variant="text" @click="setAnchor(null)">Revenir au présent</v-btn>
      </template>
    </v-alert>

    <!-- Liste -->
    <div v-if="error && !items.length" class="state">
      <v-empty-state :icon="mdiWifiOff" title="Impossible de charger la volière" :text="error">
        <template #actions><v-btn color="primary" @click="reload">Réessayer</v-btn></template>
      </v-empty-state>
    </div>

    <template v-else>
      <section v-for="day in days" :key="day.key" class="day">
        <h2 class="day-header">
          <span>{{ day.label }}</span>
          <span class="day-count">{{ day.items.length }}</span>
        </h2>
        <div class="day-list">
          <EventRow
            v-for="item in day.items"
            :key="item.id"
            :item="item"
            :compact="prefs.compact"
            :expanded="expanded.has(item.id)"
            @toggle="toggle(item.id)"
            @mail="mailItem = item"
            @delete="deleteItem = item"
          />
        </div>
      </section>

      <div v-if="loading" class="py-2">
        <v-skeleton-loader v-for="n in (items.length ? 3 : 8)" :key="n" type="list-item-avatar-two-line" class="bg-transparent" />
      </div>

      <div v-if="!loading && loaded && !visible.length" class="state">
        <v-empty-state
          :image="image('confused')"
          :title="items.length || numero ? 'Aucune notification ne correspond' : 'Aucune chauve-souris pour le moment'"
          :text="items.length || numero ? 'Modifiez la recherche ou les filtres.' : emptyText"
        >
          <template v-if="items.length || numero" #actions>
            <v-btn variant="tonal" @click="search = ''; numero = ''; prefs.eventFilters = []">Effacer les filtres</v-btn>
          </template>
        </v-empty-state>
      </div>

      <div ref="sentinel" class="sentinel" />
      <div v-if="loaded && !done && !loading" class="text-center py-4">
        <v-btn variant="tonal" @click="loadMore(true)">{{ searching ? `Chercher plus loin (${items.length} notifications parcourues)` : 'Charger plus' }}</v-btn>
      </div>
      <div v-if="done && items.length" class="end">
        <v-icon :icon="mdiBat" size="18" class="mr-2" /> Vous avez tout vu.
      </div>
    </template>

    <!-- Mail d'origine -->
    <v-dialog :model-value="!!mailItem" max-width="760" scrollable @update:model-value="mailItem = null">
      <v-card v-if="mailItem" class="card-outlined">
        <v-card-title class="d-flex align-center ga-2 pt-4">
          <v-icon :icon="mdiEmailOutline" />
          <span class="text-wrap">{{ mailItem.event.mail_subject || 'Mail d\'origine' }}</span>
        </v-card-title>
        <v-card-subtitle>{{ formatDateTime(mailItem.time) }} | {{ mailItem.event.owner_nom }}</v-card-subtitle>
        <v-divider class="mt-3" />
        <v-card-text>
          <div class="mono pre-wrap">{{ mailItem.event.mail_body || 'Contenu indisponible.' }}</div>
        </v-card-text>
        <v-divider />
        <v-card-actions>
          <v-btn :prepend-icon="mdiContentCopy" @click="copyText(mailItem.event.mail_body || '', 'Mail copié')">Copier</v-btn>
          <v-spacer />
          <v-btn color="primary" variant="tonal" @click="mailItem = null">Fermer</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Suppression -->
    <v-dialog :model-value="!!deleteItem" max-width="480" @update:model-value="deleteItem = null">
      <v-card v-if="deleteItem" class="card-outlined">
        <v-card-title class="pt-4">Supprimer cette chauve-souris ?</v-card-title>
        <v-card-text>
          <div class="mb-3 text-medium-emphasis">« {{ deleteItem.summary }} »</div>
          Elle disparaîtra pour vous et pour tous les membres de vos coteries. Cette action est définitive.
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn @click="deleteItem = null">Annuler</v-btn>
          <v-btn color="error" variant="flat" :loading="deleting" @click="confirmDelete">Supprimer</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useDisplay } from 'vuetify'
import {
  mdiMagnify, mdiCalendarClock, mdiRefresh, mdiTimerOutline, mdiClose, mdiArrowUp, mdiHistory, mdiWifiOff, mdiBat,
  mdiEmailOutline, mdiContentCopy, mdiViewHeadline, mdiViewAgendaOutline,
} from '@mdi/js'
import CoterieSelect from '../components/CoterieSelect.vue'
import NumeroField from '../components/NumeroField.vue'
import EventRow from '../components/EventRow.vue'
import { deleteEvent, getAdminCoteries, getEvents } from '../lib/api'
import { EVENT_TYPES, normalizeEvent } from '../lib/events'
import { TOUTES, groups, loadGroups, allMemberCoteries } from '../lib/coteries'
import { prefs, REFRESH_OPTIONS, retenu } from '../lib/prefs'
import { copyText, notify } from '../lib/notify'
import { dayKey, dayLabel, formatDateTime, wallToEpoch } from '../lib/time'
import { image } from '../lib/images'

const { mdAndUp } = useDisplay()
const desktop = computed(() => mdAndUp.value)

const PAGE = 30
const refreshLabel = computed(() => {
  const o = REFRESH_OPTIONS.find((x) => x.sec === prefs.refreshSec)
  return o && o.sec ? 'Actualisation automatique : ' + o.label.toLowerCase() : 'Actualisation automatique désactivée'
})

const coterieId = ref(null)
const parmi = retenu('voliere.parmi', null) // administrateur : une coterie parmi toutes
const parmiListe = ref([])
const items = ref([])
const loading = ref(false)
const loaded = ref(false)
const refreshing = ref(false)
const done = ref(false)
const error = ref(null)
const route = useRoute()
// Un lien vers un trõll ou un événement précis ne reprend pas la recherche précédente, qui le cacherait
const lien = route.query.numero !== undefined || route.query.avant !== undefined
const search = lien ? ref('') : retenu('voliere.recherche', '', { onglet: true })
const numero = lien ? ref(/^\d+$/.test(route.query.numero || '') ? route.query.numero : '') : retenu('voliere.numero', '', { onglet: true }) // ?numero= : depuis la carte ou le Trollarium
const expanded = reactive(new Set())
const incoming = ref([])
const anchor = ref(null) // heure murale (ms) ou null
const anchorInput = ref('')
const dateMenu = ref(false)
const mailItem = ref(null)
const deleteItem = ref(null)
const deleting = ref(false)
const sentinel = ref(null)
let generation = 0
let pollTimer = null
let observer = null

const emptyText = computed(() => groups.perso && coterieId.value === groups.perso.id
  ? "SCIZ n'a encore reçu aucune notification pour votre trõll. Vérifiez que MountyHall envoie bien vos notifications à votre adresse SCIZ (page Profil)."
  : "Aucun membre de cette coterie n'a encore partagé d'événement.")

const anchorLabel = computed(() => (anchor.value ? formatDateTime(anchor.value).slice(0, 17).replace(' ', ' à ') : ''))

// --- Affichage ---
const visible = computed(() => {
  const q = (search.value || '').trim().toLowerCase()
  const filters = prefs.eventFilters
  return items.value.filter((it) =>
    (!filters.length || filters.includes(it.type.key)) &&
    (!q || q.split(/\s+/).every((w) => it.search.includes(w))))
})

const days = computed(() => {
  const out = []
  let cur = null
  for (const it of visible.value) {
    const key = dayKey(it.time)
    if (!cur || cur.key !== key) {
      cur = { key, label: dayLabel(it.time), items: [] }
      out.push(cur)
    }
    cur.items.push(it)
  }
  return out
})

function toggle (id) {
  if (expanded.has(id)) expanded.delete(id)
  else expanded.add(id)
}

// --- Chargement ---
function sortItems (list) {
  return list.sort((a, b) => b.time - a.time || b.id - a.id)
}

function merge (newItems) {
  const known = new Set(items.value.map((i) => i.id))
  const added = newItems.filter((i) => !known.has(i.id))
  if (added.length) items.value = sortItems(items.value.concat(added))
  return added.length
}

// La recherche filtre dans le navigateur (côté serveur, chercher dans 12 Go de mails prend des minutes) :
// pendant une recherche, pages plus grandes et au plus SEARCH_AUTO pages chargées d'affilée, puis un bouton.
const SEARCH_PAGE = 100
const SEARCH_AUTO = 3
let searchLoads = 0
const searching = computed(() => !!(search.value || '').trim())
watch(search, () => { searchLoads = 0; nextTick(() => { if (sentinelVisible()) loadMore() }) })

async function loadMore (manual = false) {
  if (loading.value || done.value || coterieId.value === null) return
  if (searching.value) {
    if (manual) searchLoads = 0
    else if (searchLoads >= SEARCH_AUTO) return
    searchLoads++
  }
  const gen = generation
  const limit = searching.value ? SEARCH_PAGE : PAGE
  loading.value = true
  error.value = null
  try {
    const res = await getEvents(coterieId.value, nextPageQuery(limit))
    if (gen !== generation) return
    const list = (res.events || []).map(normalizeEvent).filter((i) => !Number.isNaN(i.time))
    merge(list)
    if ((res.events || []).length < limit) done.value = true
    loaded.value = true
  } catch (e) {
    if (gen !== generation) return
    error.value = e.message
    notify.error(e.message)
  } finally {
    if (gen === generation) loading.value = false
  }
  // Si la fin de liste est encore visible (écran haut, filtres), on continue
  await nextTick()
  if (gen === generation && !done.value && !error.value && sentinelVisible()) loadMore()
}

// Page suivante « par curseur » : les événements antérieurs ou égaux au plus ancien déjà affiché,
// en sautant ceux de la même seconde déjà reçus. Contrairement à un décalage croissant, le coût
// côté serveur ne grandit pas à mesure qu'on descend dans l'historique.
function nextPageQuery (limit = PAGE) {
  const oldest = items.value[items.value.length - 1]
  if (!oldest) {
    return { limit, offset: 0, lastTime: anchor.value ? wallToEpoch(anchor.value) : 0, revert: !!anchor.value, types: serverTypes(), numero: numero.value, coterie: parmiQuery() }
  }
  const sameSecond = items.value.filter((i) => i.time === oldest.time).length
  return { limit, offset: sameSecond, lastTime: wallToEpoch(oldest.time), revert: true, types: serverTypes(), numero: numero.value, coterie: parmiQuery() }
}

// Les filtres de type sont appliqués par le serveur : sinon, pour un type rare, il faudrait
// parcourir des centaines de pages pour remplir l'écran.
function serverTypes () {
  return EVENT_TYPES.filter((t) => prefs.eventFilters.includes(t.key)).map((t) => t.sciz)
}

function sentinelVisible () {
  if (!sentinel.value) return false
  const r = sentinel.value.getBoundingClientRect()
  return r.top < window.innerHeight + 400
}

function reset () {
  generation++
  items.value = []
  incoming.value = []
  expanded.clear()
  done.value = false
  loaded.value = false
  loading.value = false
  error.value = null
}

async function reload () {
  if (coterieId.value === null) return init()   // le premier chargement avait échoué
  refreshing.value = true
  reset()
  await loadMore()
  refreshing.value = false
}

// --- Nouveaux événements (au rythme choisi, au présent, et seulement si la page a le focus : économie) ---
async function poll () {
  if (anchor.value || !document.hasFocus() || !loaded.value || coterieId.value === null || !items.value.length) return
  const gen = generation
  try {
    const newest = items.value[0].time
    const res = await getEvents(coterieId.value, { limit: 50, offset: 0, lastTime: wallToEpoch(newest), revert: false, types: serverTypes(), numero: numero.value, coterie: parmiQuery() })
    if (gen !== generation) return
    const known = new Set(items.value.map((i) => i.id).concat(incoming.value.map((i) => i.id)))
    const fresh = (res.events || []).map(normalizeEvent).filter((i) => !known.has(i.id))
    if (!fresh.length) return
    incoming.value = incoming.value.concat(fresh)
    if (window.scrollY < 120) mergeIncoming(false)
  } catch {
    // silencieux : on réessaiera au prochain tour
  }
}

function mergeIncoming (scroll) {
  merge(incoming.value)
  incoming.value = []
  if (scroll) window.scrollTo({ top: 0, behavior: 'smooth' })
}

// --- Remonter le temps ---
function setAnchor (value) {
  dateMenu.value = false
  anchor.value = value ? Date.parse(value + (value.length === 16 ? ':00' : '') + 'Z') : null
  if (!value) anchorInput.value = ''
  reload()
}

// --- Suppression ---
async function confirmDelete () {
  const it = deleteItem.value
  deleting.value = true
  try {
    const res = await deleteEvent(it.id)
    items.value = items.value.filter((i) => i.id !== it.id)
    notify.success(res.message || 'Événement supprimé')
    deleteItem.value = null
  } catch (e) {
    notify.error(e.message)
  } finally {
    deleting.value = false
  }
}

const parmiQuery = () => (coterieId.value === TOUTES.id ? parmi.value : null)

// --- Filtres : rechargement depuis le serveur (après une courte pause si on en coche plusieurs) ---
let filterTimer = null
watch([() => prefs.eventFilters.join(','), numero, parmi], () => {
  if (coterieId.value === null) return
  reset() // vide la liste tout de suite : plus aucun chargement avec les anciens filtres
  clearTimeout(filterTimer)
  filterTimer = setTimeout(loadMore, 250)
})

// --- Coterie ---
watch(coterieId, (id, old) => {
  if (id === null || id === old) return
  prefs.coterieId = id
  if (id === TOUTES.id && !parmiListe.value.length) getAdminCoteries().then((r) => { parmiListe.value = r.coteries }).catch((e) => notify.error(e.message))
  reload()
})

onMounted(init)

async function init () {
  error.value = null
  try {
    await loadGroups()
  } catch (e) {
    error.value = e.message
    return
  }
  const list = allMemberCoteries()
  const demandee = list.find((c) => c.id === Number(route.query.c))
  const remembered = list.find((c) => c.id === prefs.coterieId)
  if (/^\d+$/.test(route.query.avant || '')) anchor.value = Number(route.query.avant)   // ?avant= : un événement précis, depuis le Trollarium
  coterieId.value = (demandee || remembered || list[0] || {}).id ?? null

  observer = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) loadMore()
  }, { rootMargin: '400px 0px' })
  if (sentinel.value) observer.observe(sentinel.value)
  startPolling()
  window.addEventListener('focus', poll)   // retour sur la page : rattrape tout de suite
}

function startPolling () {
  clearInterval(pollTimer)
  pollTimer = prefs.refreshSec ? setInterval(poll, prefs.refreshSec * 1000) : null
}
watch(() => prefs.refreshSec, startPolling)

onBeforeUnmount(() => {
  generation++
  clearTimeout(filterTimer)
  clearInterval(pollTimer)
  observer && observer.disconnect()
  window.removeEventListener('focus', poll)
})
</script>

<style scoped>
.head { display: flex; align-items: flex-end; gap: 16px; margin-bottom: 20px; }
.head-select { flex: 0 1 340px; }
.toolbar { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.toolbar-search { flex: 1 1 auto; }
.toolbar-numero { flex: 0 0 175px; }
.parmi { max-width: 360px; }
.toolbar-btn { height: 40px !important; }
.filters { margin-bottom: 12px; }
.filters :deep(.v-chip) { margin-top: 2px; margin-bottom: 2px; }
.incoming {
  position: sticky;
  top: calc(var(--v-layout-top, 0px) + 12px);
  z-index: 4;
  display: flex; justify-content: center;
  margin-bottom: 8px;
}
.day { margin-bottom: 8px; }
.day-header {
  position: sticky;
  top: var(--v-layout-top, 0px);
  z-index: 3;
  display: flex; align-items: center; gap: 10px;
  padding: 10px 4px 8px;
  font-size: 0.82rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  background: rgb(var(--v-theme-background));
}
.day-header::after {
  content: '';
  flex: 1;
  height: 1px;
  background: rgba(var(--v-border-color), var(--v-border-opacity));
}
.day-count {
  font-size: 0.72rem;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 99px;
  background: rgba(var(--v-theme-on-surface), 0.07);
  letter-spacing: 0;
}
.day-list {
  display: flex; flex-direction: column; gap: 2px;
  background: rgb(var(--v-theme-surface));
  border: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 14px;
  padding: 4px;
}
.state { padding: 32px 0; }
.sentinel { height: 1px; }
.end {
  display: flex; align-items: center; justify-content: center;
  padding: 24px 0 8px;
  opacity: 0.55;
  font-size: 0.9rem;
}
@media (max-width: 959px) {
  .head { margin-bottom: 12px; }
  .head-select { flex: 1 1 auto; max-width: none; }
  .toolbar { gap: 2px; }
  .filters { margin-left: -12px; margin-right: -12px; padding: 0 8px; }
  .day-list { margin: 0 -4px; }
}
@media (max-width: 599px) {
  .toolbar { flex-wrap: wrap; row-gap: 8px; }
  .toolbar-search { flex-basis: 100%; }
  .toolbar-numero { flex: 1 1 120px; }
}
.filters-row { display: flex; align-items: flex-start; flex-wrap: wrap; gap: 4px; }
.filters-row .filters { flex: 0 1 auto; min-width: 0; }
.show-all { margin-top: 4px; flex: 0 0 auto; }
</style>
