<template>
  <div class="page admin">
    <h1 class="page-title">Administration</h1>
    <div class="page-subtitle mb-4">Statistiques et flux de toutes les notifications, toutes coteries confondues. Réservé au créateur et à sa maisonnée.</div>

    <v-alert v-if="error" type="error" variant="tonal" class="mb-4">{{ error }}</v-alert>

    <div class="stats">
      <v-card v-for="s in tiles" :key="s.label" class="card-outlined pa-3">
        <div class="text-medium-emphasis text-body-small">{{ s.label }}</div>
        <div class="stat-value">{{ s.value }}</div>
      </v-card>
    </div>

    <div v-if="stats" class="lists">
      <v-card class="card-outlined pa-3">
        <div class="font-weight-medium mb-2">Événements par type (7 jours)</div>
        <div v-for="t in stats.types_7j" :key="t.type" class="line"><span>{{ t.type }}</span><span>{{ fmt(t.nombre) }}</span></div>
      </v-card>
      <v-card class="card-outlined pa-3">
        <div class="font-weight-medium mb-2">Trõlls les plus notifiés (7 jours)</div>
        <div v-for="t in stats.top_7j" :key="t.id" class="line"><span>{{ t.nom || '?' }} ({{ t.id }})</span><span>{{ fmt(t.nombre) }}</span></div>
      </v-card>
    </div>

    <div class="d-flex align-center flex-wrap ga-2 mt-6 mb-2">
      <div class="font-weight-medium">Toutes les notifications</div>
      <v-spacer />
      <v-select v-model="types" :items="EVENT_TYPES" item-title="label" item-value="sciz" label="Types" multiple chips closable-chips clearable density="compact" hide-details class="filter" />
      <v-autocomplete v-model="coterie" :items="coteries" item-title="nom" item-value="id" label="Coterie" clearable density="compact" hide-details class="filter" />
      <v-btn icon variant="text" aria-label="Actualiser maintenant" :loading="loading && !items.length" @click="reload">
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
    <div class="events">
      <EventRow
        v-for="item in items"
        :key="item.id"
        :item="item"
        :compact="prefs.compact"
        :expanded="expanded.has(item.id)"
        @toggle="expanded.has(item.id) ? expanded.delete(item.id) : expanded.add(item.id)"
        @mail="mailItem = item"
      />
    </div>
    <div class="text-center py-4">
      <v-btn v-if="!done" variant="tonal" :loading="loading" @click="loadMore">Charger plus</v-btn>
    </div>

    <v-dialog :model-value="!!mailItem" max-width="760" scrollable @update:model-value="mailItem = null">
      <v-card v-if="mailItem" class="card-outlined">
        <v-card-title class="pt-4">{{ mailItem.event.mail_subject }}</v-card-title>
        <v-card-subtitle>{{ formatDateTime(mailItem.time) }} | {{ mailItem.event.owner_nom }} ({{ mailItem.event.owner_id }})</v-card-subtitle>
        <v-card-text><pre class="mail">{{ mailItem.event.mail_body }}</pre></v-card-text>
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { mdiRefresh, mdiTimerOutline } from '@mdi/js'
import EventRow from '../components/EventRow.vue'
import { getAdminStats, getAdminEvents, getAdminCoteries } from '../lib/api'
import { normalizeEvent, EVENT_TYPES } from '../lib/events'
import { prefs, REFRESH_OPTIONS } from '../lib/prefs'
import { formatDateTime, wallToEpoch } from '../lib/time'

const PAGE = 50
const stats = ref(null)
const items = ref([])
const expanded = reactive(new Set())
const loading = ref(false)
const done = ref(false)
const error = ref(null)
const mailItem = ref(null)
const types = ref([])
const coterie = ref(null)
const coteries = ref([])
let pollTimer = null
let gen = 0   // incrémenté à chaque rechargement : une réponse arrivée après un changement de filtre est ignorée
const filters = () => ({ types: types.value, coterie: coterie.value })
const refreshLabel = computed(() => {
  const o = REFRESH_OPTIONS.find((x) => x.sec === prefs.refreshSec)
  return o && o.sec ? 'Actualisation automatique : ' + o.label.toLowerCase() : 'Actualisation automatique désactivée'
})

const fmt = (n) => (n ?? 0).toLocaleString('fr-FR')
const tiles = computed(() => {
  const s = stats.value
  if (!s) return []
  return [
    { label: 'Trõlls inscrits', value: fmt(s.utilisateurs) },
    { label: 'Maisonnées inscrites', value: fmt(s.maisonnees) },
    { label: 'Coteries', value: fmt(s.coteries) },
    { label: 'Canaux Discord branchés', value: fmt(s.canaux_discord) },
    { label: 'Événements (estimation)', value: fmt(s.evenements) },
    { label: 'Événements, 24 h', value: fmt(s.evenements_24h) },
    { label: 'Événements, 7 jours', value: fmt(s.evenements_7j) },
    { label: 'Trõlls actifs, 7 jours', value: fmt(s.actifs_7j) },
    { label: 'Appels MountyHall, 24 h', value: fmt(s.appels_mh_24h) },
  ]
})

async function loadMore () {
  if (loading.value || done.value) return
  const g = gen
  loading.value = true
  error.value = null
  try {
    const oldest = items.value[items.value.length - 1]
    const res = await getAdminEvents(PAGE, oldest ? wallToEpoch(oldest.time) : 0, filters())
    if (g !== gen) return
    const known = new Set(items.value.map((i) => i.id))
    const list = (res.events || []).map(normalizeEvent).filter((i) => !Number.isNaN(i.time) && !known.has(i.id))
    items.value = items.value.concat(list)
    if ((res.events || []).length < PAGE) done.value = true
  } catch (e) {
    error.value = e.message
  } finally {
    if (g === gen) loading.value = false
  }
}

async function reload () {
  gen++
  loading.value = false
  items.value = []
  expanded.clear()
  done.value = false
  getAdminStats().then((s) => { stats.value = s }).catch((e) => { error.value = e.message })
  await loadMore()
}

// Nouveaux événements en tête de liste, au rythme choisi et seulement si la page a le focus
// shortcut: relit la première page seulement ; plus de 50 événements entre deux passages laissent un trou (« Actualiser » le comble)
async function poll () {
  if (loading.value || !document.hasFocus() || !items.value.length) return
  try {
    const res = await getAdminEvents(PAGE, 0, filters())
    const known = new Set(items.value.map((i) => i.id))
    const fresh = (res.events || []).map(normalizeEvent).filter((i) => !Number.isNaN(i.time) && !known.has(i.id) && i.time >= items.value[0].time)
    if (fresh.length) items.value = fresh.concat(items.value)
  } catch (e) {
    error.value = e.message
  }
}

function startPolling () {
  clearInterval(pollTimer)
  pollTimer = prefs.refreshSec ? setInterval(poll, prefs.refreshSec * 1000) : null
}

watch([types, coterie], reload)
watch(() => prefs.refreshSec, startPolling)

onMounted(() => {
  reload()
  getAdminCoteries().then((r) => { coteries.value = r.coteries || [] }).catch((e) => { error.value = e.message })
  startPolling()
  window.addEventListener('focus', poll)
})
onBeforeUnmount(() => {
  clearInterval(pollTimer)
  window.removeEventListener('focus', poll)
})
</script>

<style scoped>
.stats { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 12px; }
.stat-value { font-size: 1.5rem; font-weight: 700; font-variant-numeric: tabular-nums; }
.lists { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px; margin-top: 12px; }
.line { display: flex; justify-content: space-between; gap: 12px; padding: 2px 0; font-variant-numeric: tabular-nums; }
.mail { white-space: pre-wrap; font-size: 0.85rem; }
.filter { min-width: 200px; max-width: 320px; }
</style>
