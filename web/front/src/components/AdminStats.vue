<template>
  <div>
    <div class="d-flex align-center flex-wrap ga-3 mb-3">
      <v-btn-toggle v-model="gran" mandatory density="compact" variant="outlined" divided color="primary">
        <v-btn v-for="g in GRANS" :key="g.value" :value="g.value" size="small">{{ g.label }}</v-btn>
      </v-btn-toggle>
      <v-text-field v-if="gran === 'jour'" v-model="jour" type="date" :max="iso(today)" density="compact" hide-details class="picker" />
      <v-select v-else v-model="debut" :items="options" density="compact" hide-details class="picker" />
      <v-spacer />
      <div v-if="data" class="text-body-small text-medium-emphasis">
        Période comparée : {{ range(data.precedente.debut, data.precedente.fin) }}
      </div>
    </div>

    <v-alert v-if="error" type="error" variant="tonal" class="mb-3">{{ error }}</v-alert>

    <div class="cards" :class="{ loading }">
      <v-card class="card-outlined pa-4">
        <div class="label">Maisonnées inscrites</div>
        <div class="value">{{ fmt(data?.maisonnees) }}</div>
        <div class="text-body-small text-medium-emphasis">Total actuel</div>
      </v-card>
      <v-card class="card-outlined pa-4">
        <div class="label">Coteries de groupe</div>
        <div class="value">{{ fmt(data?.coteries) }}</div>
        <div class="text-body-small text-medium-emphasis">Total actuel</div>
      </v-card>
      <v-card class="card-outlined pa-4 wide">
        <div class="d-flex align-center ga-2">
          <div class="label">Événements</div>
          <v-spacer />
          <v-select
            v-model="types" :items="EVENT_TYPES" item-title="label" item-value="sciz" placeholder="Tous les types"
            multiple density="compact" hide-details variant="plain" class="types"
          >
            <template #selection="{ index }">
              <span v-if="index === 0" class="text-body-small">{{ types.length === 1 ? typeLabel(types[0]) : types.length + ' types' }}</span>
            </template>
          </v-select>
        </div>
        <Stat :pair="data?.evenements" :days="days" />
      </v-card>
      <v-card class="card-outlined pa-4">
        <div class="label">Appels MountyHall</div>
        <Stat :pair="data?.appels_mh" :days="days" />
      </v-card>
      <v-card v-for="h in data?.integrations || []" :key="h.type" class="card-outlined pa-4">
        <div class="d-flex align-center ga-2">
          <img :src="image('logo-' + h.type.toLowerCase())" alt="" class="logo">
          <div class="label">{{ h.type }}</div>
        </div>
        <div class="value">{{ fmt(h.branchees) }} <span class="unit">branchées</span></div>
        <div class="sub"><span>{{ fmt(h.actives[0]) }} active{{ h.actives[0] > 1 ? 's' : '' }}</span><Delta :pair="h.actives" /></div>
        <div class="sub"><span>{{ fmt(h.appels[0]) }} {{ h.type === 'Discord' ? 'commande' : 'appel' }}{{ h.appels[0] > 1 ? 's' : '' }}</span><Delta :pair="h.appels" /></div>
        <div v-if="days >= 2" class="text-body-small text-medium-emphasis">{{ fmt(Math.round(h.appels[0] / days)) }} par jour en moyenne</div>
      </v-card>
    </div>
  </div>
</template>

<script setup>
import { computed, h, ref, watch } from 'vue'
import { getAdminStats } from '../lib/api'
import { EVENT_TYPES } from '../lib/events'
import { image } from '../lib/images'

const GRANS = [{ value: 'jour', label: 'Jour' }, { value: 'semaine', label: 'Semaine' }, { value: 'mois', label: 'Mois' }, { value: 'annee', label: 'Année' }]
const FIRST_YEAR = 2021   // premier événement gardé en base
const today = new Date()
const pad = (n) => String(n).padStart(2, '0')
const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
const fmt = (n) => (n ?? 0).toLocaleString('fr-FR')
const typeLabel = (s) => EVENT_TYPES.find((t) => t.sciz === s)?.label || s

function monday (d) {
  const m = new Date(d.getFullYear(), d.getMonth(), d.getDate())
  m.setDate(m.getDate() - ((m.getDay() + 6) % 7))
  return m
}

// Les périodes proposées, de la plus récente à la plus ancienne
const options = computed(() => {
  const list = []
  if (gran.value === 'semaine') {
    for (let i = 0, m = monday(today); i < 104; i++, m.setDate(m.getDate() - 7))
      list.push({ value: iso(m), title: 'Semaine du ' + m.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' }) })
  } else if (gran.value === 'mois') {
    for (let d = new Date(today.getFullYear(), today.getMonth(), 1); d.getFullYear() >= FIRST_YEAR; d.setMonth(d.getMonth() - 1)) {
      const t = d.toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' })
      list.push({ value: iso(d), title: t.charAt(0).toUpperCase() + t.slice(1) })
    }
  } else {
    for (let y = today.getFullYear(); y >= FIRST_YEAR; y--) list.push({ value: `${y}-01-01`, title: String(y) })
  }
  return list
})

const gran = ref('mois')
const debut = ref(null)
const jour = ref(iso(today))
const types = ref([])
const data = ref(null)
const loading = ref(false)
const error = ref(null)
watch(gran, () => { debut.value = gran.value === 'jour' ? null : options.value[0].value }, { immediate: true })

const days = computed(() => data.value?.periode.jours || 0)
let gen = 0
async function load () {
  const start = gran.value === 'jour' ? jour.value : debut.value
  if (!start) return
  const g = ++gen
  loading.value = true
  error.value = null
  try {
    const res = await getAdminStats({ gran: gran.value, debut: start, types: types.value })
    if (g === gen) data.value = res
  } catch (e) {
    if (g === gen) error.value = e.message
  } finally {
    if (g === gen) loading.value = false
  }
}
watch([gran, debut, jour, types], load, { immediate: true })

const dt = (s) => new Date(s)
function range (a, b) {
  const A = dt(a); const B = new Date(dt(b) - 1)
  const day = { day: 'numeric', month: 'short', year: 'numeric' }
  const withHour = dt(b).getHours() || dt(b).getMinutes()
  const end = withHour ? dt(b).toLocaleString('fr-FR', { ...day, hour: '2-digit', minute: '2-digit' }) : B.toLocaleDateString('fr-FR', day)
  if (iso(A) === iso(B)) return `le ${A.toLocaleDateString('fr-FR', day)}` + (withHour ? ` jusqu'à ${dt(b).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}` : '')
  return `du ${A.toLocaleDateString('fr-FR', day)} au ${end}`
}

// Variation par rapport à la période précédente
const Delta = (props) => {
  const [cur, prev] = props.pair || [0, 0]
  if (!prev) return cur ? h('span', { class: 'delta up' }, 'nouveau') : null
  const pct = Math.round(((cur - prev) / prev) * 100)
  return h('span', { class: ['delta', pct > 0 ? 'up' : pct < 0 ? 'down' : ''], title: 'Période précédente : ' + fmt(prev) }, (pct > 0 ? '+' : '') + pct + ' %')
}
Delta.props = ['pair']

const Stat = (props) => {
  const [cur] = props.pair || [0, 0]
  return [
    h('div', { class: 'value' }, [fmt(cur), ' ', h(Delta, { pair: props.pair })]),
    props.days >= 2 ? h('div', { class: 'text-body-small text-medium-emphasis' }, fmt(Math.round(cur / props.days)) + ' par jour en moyenne') : null,
  ]
}
Stat.props = ['pair', 'days']
</script>

<style scoped>
.cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 12px; transition: opacity 0.15s; }
.cards.loading { opacity: 0.55; }
.wide { grid-column: span 2; }
@media (max-width: 600px) { .wide { grid-column: auto; } }
.label { font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.04em; color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity)); }
:deep(.value) { font-size: 1.6rem; font-weight: 700; font-variant-numeric: tabular-nums; margin: 4px 0 2px; }
.unit { font-size: 0.9rem; font-weight: 400; color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity)); }
.sub { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-variant-numeric: tabular-nums; }
.picker { max-width: 220px; }
.types { max-width: 170px; margin-top: -6px; }
.logo { width: 18px; height: 18px; object-fit: contain; }
:deep(.delta) { font-size: 0.8rem; font-weight: 600; padding: 1px 6px; border-radius: 6px; background: rgba(var(--v-theme-on-surface), 0.06); vertical-align: middle; }
:deep(.delta.up) { color: rgb(var(--v-theme-success)); background: rgba(var(--v-theme-success), 0.1); }
:deep(.delta.down) { color: rgb(var(--v-theme-error)); background: rgba(var(--v-theme-error), 0.1); }
</style>
