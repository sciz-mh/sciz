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

    <div class="d-flex align-center mt-6 mb-2">
      <div class="font-weight-medium">Toutes les notifications</div>
      <v-spacer />
      <v-btn variant="text" :prepend-icon="mdiRefresh" :loading="loading && !items.length" @click="reload">Actualiser</v-btn>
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
import { computed, onMounted, reactive, ref } from 'vue'
import { mdiRefresh } from '@mdi/js'
import EventRow from '../components/EventRow.vue'
import { getAdminStats, getAdminEvents } from '../lib/api'
import { normalizeEvent } from '../lib/events'
import { prefs } from '../lib/prefs'
import { formatDateTime, wallToEpoch } from '../lib/time'

const PAGE = 50
const stats = ref(null)
const items = ref([])
const expanded = reactive(new Set())
const loading = ref(false)
const done = ref(false)
const error = ref(null)
const mailItem = ref(null)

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
  loading.value = true
  error.value = null
  try {
    const oldest = items.value[items.value.length - 1]
    const res = await getAdminEvents(PAGE, oldest ? wallToEpoch(oldest.time) : 0)
    const known = new Set(items.value.map((i) => i.id))
    const list = (res.events || []).map(normalizeEvent).filter((i) => !Number.isNaN(i.time) && !known.has(i.id))
    items.value = items.value.concat(list)
    if ((res.events || []).length < PAGE) done.value = true
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function reload () {
  items.value = []
  expanded.clear()
  done.value = false
  getAdminStats().then((s) => { stats.value = s }).catch((e) => { error.value = e.message })
  await loadMore()
}

onMounted(reload)
</script>

<style scoped>
.stats { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 12px; }
.stat-value { font-size: 1.5rem; font-weight: 700; font-variant-numeric: tabular-nums; }
.lists { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px; margin-top: 12px; }
.line { display: flex; justify-content: space-between; gap: 12px; padding: 2px 0; font-variant-numeric: tabular-nums; }
.mail { white-space: pre-wrap; font-size: 0.85rem; }
</style>
