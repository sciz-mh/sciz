<template>
  <div class="page admin">
    <h1 class="page-title">Administration</h1>
    <div class="page-subtitle mb-4">Statistiques et flux de toutes les notifications, toutes coteries confondues. Réservé au créateur de SCIZ.</div>

    <v-alert v-if="error" type="error" variant="tonal" class="mb-4">{{ error }}</v-alert>

    <v-card class="card-outlined pa-4 mb-6">
      <div class="font-weight-medium mb-2">Se connecter en tant que</div>
      <div class="d-flex align-center flex-wrap ga-2">
        <v-autocomplete
          v-model="asUser" :items="users" item-title="label" item-value="id" :loading="usersLoading"
          placeholder="Nom ou numéro du trõll inscrit" no-data-text="Aucun inscrit trouvé (2 caractères au moins)" no-filter clearable density="compact" hide-details class="as-user"
          @update:search="searchUsers"
        />
        <v-btn color="warning" variant="flat" :disabled="!asUser" :loading="switching" :prepend-icon="mdiIncognito" @click="switchTo">Se connecter</v-btn>
      </div>
      <div class="text-body-small text-medium-emphasis mt-2">Pour une heure, en son nom. Un bandeau permet de revenir à votre compte ; le passage est inscrit dans le journal.</div>
    </v-card>

    <AdminStats />

    <div class="d-flex align-center flex-wrap ga-2 mt-6 mb-2">
      <div class="font-weight-medium">Toutes les notifications</div>
      <v-spacer />
      <v-select v-model="types" :items="EVENT_TYPES" item-title="label" item-value="sciz" label="Types" multiple chips closable-chips clearable density="compact" hide-details class="filter" />
      <v-autocomplete v-model="coterie" :items="coteries" item-title="nom" item-value="id" label="Coterie" clearable density="compact" hide-details class="filter" />
      <NumeroField v-model="numero" class="numero" />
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
        v-for="item in visibles"
        :key="item.id"
        :item="item"
        :compact="prefs.compact"
        :expanded="expanded.has(item.id)"
        @toggle="expanded.has(item.id) ? expanded.delete(item.id) : expanded.add(item.id)"
        @mail="mailItem = item"
      />
    </div>
    <div class="text-center py-4">
      <div v-if="done && !visibles.length" class="text-medium-emphasis">Aucune notification ne correspond.</div>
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
import { mdiRefresh, mdiTimerOutline, mdiIncognito } from '@mdi/js'
import EventRow from '../components/EventRow.vue'
import NumeroField from '../components/NumeroField.vue'
import AdminStats from '../components/AdminStats.vue'
import { getAdminEvents, getAdminCoteries, getAdminUsers, impersonate } from '../lib/api'
import { normalizeEvent, EVENT_TYPES } from '../lib/events'
import { prefs, REFRESH_OPTIONS } from '../lib/prefs'
import { formatDateTime, wallToEpoch } from '../lib/time'

const PAGE = 50
const items = ref([])
// Bulles et effets de zone : un seul événement affiché par mail (les autres restent dans items, pour la pagination)
const visibles = computed(() => items.value.filter((i) => !i.event.doublon))
const expanded = reactive(new Set())
const loading = ref(false)
const done = ref(false)
const error = ref(null)
const mailItem = ref(null)
const types = ref([])
const coterie = ref(null)
const numero = ref('')
const coteries = ref([])
let pollTimer = null

// Impersonation
const asUser = ref(null)
const users = ref([])
const usersLoading = ref(false)
const switching = ref(false)
let usersTimer = null
function searchUsers (q) {
  clearTimeout(usersTimer)
  if (!q || q.length < 2) return
  usersTimer = setTimeout(async () => {
    usersLoading.value = true
    try {
      users.value = (await getAdminUsers(q)).users.map((u) => ({ ...u, label: `${u.nom} (${u.id})` }))
    } catch (e) { error.value = e.message } finally { usersLoading.value = false }
  }, 300)
}
async function switchTo () {
  switching.value = true
  try {
    await impersonate(asUser.value)
    window.location.assign('/voliere')
  } catch (e) {
    error.value = e.message
    switching.value = false
  }
}
let gen = 0   // incrémenté à chaque rechargement : une réponse arrivée après un changement de filtre est ignorée
const filters = () => ({ types: types.value, coterie: coterie.value, numero: numero.value })
const refreshLabel = computed(() => {
  const o = REFRESH_OPTIONS.find((x) => x.sec === prefs.refreshSec)
  return o && o.sec ? 'Actualisation automatique : ' + o.label.toLowerCase() : 'Actualisation automatique désactivée'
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

watch([types, coterie, numero], reload)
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
.mail { white-space: pre-wrap; font-size: 0.85rem; }
.filter { min-width: 200px; max-width: 320px; }
.numero { flex: 0 0 175px; }
.as-user { min-width: 260px; max-width: 420px; }
</style>
