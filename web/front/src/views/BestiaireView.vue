<template>
  <div class="page bestiaire">
    <div class="intro">
      <h1 class="page-title d-none d-md-block">Bestiaire</h1>
      <div class="page-subtitle">
        Les connaissances des monstres de toute la communauté, consolidées monstre par monstre.
        <span v-if="count !== null" class="count">{{ count.toLocaleString('fr-FR') }} CdM partagées</span>
      </div>
    </div>

    <v-autocomplete
      v-model="selected"
      v-model:search="query"
      :items="results"
      item-title="nom"
      return-object
      no-filter
      clearable
      autofocus
      :loading="searching"
      :prepend-inner-icon="mdiMagnify"
      placeholder="Nom du monstre, par exemple « Gobelin » ou « Squelette Ancien »"
      :no-data-text="noDataText"
      hide-details
      class="search"
      aria-label="Rechercher un monstre"
      :menu-props="{ maxHeight: 380 }"
    >
      <template #item="{ props: itemProps, item }">
        <v-list-item v-bind="itemProps" :title="item.nom">
          <template #prepend>
            <TrollAvatar :src="item.blason_uri" :name="item.nom" :seed="item.nom" :size="32" class="mr-3" />
          </template>
        </v-list-item>
      </template>
    </v-autocomplete>

    <div v-if="recent.length && !selected" class="recent">
      <span class="section-title mr-2">Récemment</span>
      <v-chip v-for="r in recent" :key="r.nom" size="small" variant="tonal" class="ma-1" @click="selected = r">{{ r.nom }}</v-chip>
    </div>

    <div v-if="loading" class="mt-6">
      <v-skeleton-loader type="article, table-row-divider@3" class="rounded-lg" />
    </div>

    <v-card v-else-if="result" class="card-outlined result mt-6">
      <div class="result-head">
        <TrollAvatar :src="blason" :name="result.title" :seed="result.title" :size="72" rounded="xl" />
        <div class="min-w-0">
          <h2 class="result-title">{{ result.title }}</h2>
          <div v-if="result.basis" class="text-body-medium text-medium-emphasis">{{ result.basis }}</div>
        </div>
        <v-spacer />
        <div class="d-flex ga-2">
          <v-btn v-for="b in boutons" :key="b.titre" :icon="b.icon" :aria-label="b.titre" :to="b.to" size="small" rounded="lg" color="primary" variant="tonal" v-on="b.clic ? { click: b.clic } : {}"><v-icon :icon="b.icon" size="20" /><v-tooltip activator="parent" location="top">{{ b.titre }}</v-tooltip></v-btn>
        </div>
      </div>

      <div class="stats">
        <div v-for="s in result.stats" :key="s.label" class="stat">
          <div class="stat-label">{{ s.label }}</div>
          <div class="stat-value">{{ s.value }}</div>
        </div>
      </div>

      <dl v-if="result.facts.length" class="facts">
        <template v-for="f in result.facts" :key="f.label">
          <dt>{{ f.label }}</dt>
          <dd :class="{ 'capa-dd': typeof f.value === 'object' }">
            <CapaciteSpeciale v-if="f.value && typeof f.value === 'object'" :capacite="f.value" />
            <v-chip v-else-if="f.value === 'Oui' || f.value === 'Non'" size="small" variant="tonal" :color="f.value === 'Oui' ? 'warning' : undefined">{{ f.value }}</v-chip>
            <span v-else>{{ f.value }}</span>
          </dd>
        </template>
      </dl>
    </v-card>

    <div v-else-if="!selected" class="placeholder">
      <v-empty-state
        :icon="mdiBookOpenPageVariantOutline"
        title="Cherchez un monstre"
        text="Tapez au moins trois lettres de son nom. Ajoutez l'âge pour préciser (Jeune, Adulte, Ancien…)."
      />
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { mdiMagnify, mdiMapMarkerOutline, mdiMapMarkerMultipleOutline, mdiContentCopy, mdiBookOpenPageVariantOutline } from '@mdi/js'
import TrollAvatar from '../components/TrollAvatar.vue'
import { searchMobs, getCdmCount, getBestiaire } from '../lib/api'
import { parseCapacite } from '../lib/capacite'
import { VUE_MAX } from '../lib/carte'
import CapaciteSpeciale from '../components/CapaciteSpeciale.vue'
import { copyText, notify } from '../lib/notify'
import { useRoute } from 'vue-router'

const query = ref('')
const results = ref([])
const selected = ref(null)
const searching = ref(false)
const loading = ref(false)
const rawText = ref('')
const cible = ref(null) // { nom, age, espece } de la fiche affichée
// Tout le Hall, centré, avec les réglages d'origine de la carte
const surCarte = (texte) => ({ name: 'carte', params: { id: 'communautaire' }, query: { x: 0, y: 0, z: VUE_MAX, q: `"${texte}"` } })
const count = ref(null)
const recent = ref((() => { try { return JSON.parse(localStorage.getItem('sciz.bestiaire.recent')) || [] } catch { return [] } })())
let loadSeq = 0
let timer = null
let searchSeq = 0

const noDataText = computed(() => ((query.value || '').trim().length < 3 ? 'Tapez au moins trois lettres…' : 'Aucun monstre trouvé dans le bestiaire.'))

watch(query, (q) => {
  clearTimeout(timer)
  const v = (q || '').trim()
  if (selected.value && v === selected.value.nom) return
  if (v.length < 3) { results.value = []; return }
  timer = setTimeout(async () => {
    const seq = ++searchSeq
    searching.value = true
    try {
      const list = await searchMobs(v)
      if (seq === searchSeq) results.value = list || []
    } catch (e) {
      notify.error(e.message)
    } finally {
      if (seq === searchSeq) searching.value = false
    }
  }, 250)
})

watch(selected, async (mob) => {
  rawText.value = ''
  if (!mob) return
  const m = mob.nom.match(/^\s*(.+?)\s*\[\s*(.+?)\s*\]\s*$/)
  if (!m) return
  const seq = ++loadSeq
  loading.value = true
  try {
    const res = await getBestiaire(m[1], m[2])
    if (seq !== loadSeq) return   // une autre fiche a été demandée entre-temps
    const b = res && res.bestiaire
    cible.value = { nom: m[1], age: m[2], espece: res?.espece || m[1] }
    rawText.value = Array.isArray(b) ? b.join('') : (b || '')
    recent.value = [mob, ...recent.value.filter((r) => r.nom !== mob.nom)].slice(0, 8)
    localStorage.setItem('sciz.bestiaire.recent', JSON.stringify(recent.value))
  } catch (e) {
    notify.error(e.message)
  } finally {
    if (seq === loadSeq) loading.value = false
  }
})

// Analyse du texte renvoyé par le serveur ("Titre\nNiveau 2\nPdV : 10-30\n…\nBasé sur 4 CDM de 2 monstres")
const blason = computed(() => {
  const m = rawText.value.match(/Blason\s*:\s*(\S+)/)
  return (m && m[1]) || (selected.value && selected.value.blason_uri) || null
})
const result = computed(() => {
  if (!rawText.value) return null
  const lines = rawText.value.split('\n').map((l) => l.trim()).filter(Boolean)
  const out = { title: lines[0] || (selected.value && selected.value.nom), basis: null, stats: [], facts: [] }
  for (const line of lines.slice(1)) {
    if (/^Blason\s*:/i.test(line)) continue
    if (/^Basé sur/i.test(line)) { out.basis = line; continue }
    let label, value
    const i = line.indexOf(' : ')
    if (i > 0) { label = line.slice(0, i); value = line.slice(i + 3) } else {
      const j = line.indexOf(' ')
      label = j > 0 ? line.slice(0, j) : line
      value = j > 0 ? line.slice(j + 1) : ''
    }
    if (/^capacit/i.test(label)) out.facts.push({ label, value: parseCapacite(value) || value })
    else if (/\d/.test(value) && value.length <= 14) out.stats.push({ label, value })
    else out.facts.push({ label, value })
  }
  return out
})

const boutons = computed(() => [
  { icon: mdiMapMarkerOutline, titre: `Chercher « ${cible.value.nom} ${cible.value.age} » sur la carte communautaire`, to: surCarte(`${cible.value.nom} ${cible.value.age}`) },
  { icon: mdiMapMarkerMultipleOutline, titre: `Chercher tous les « ${cible.value.espece} » sur la carte communautaire`, to: surCarte(cible.value.espece) },
  { icon: mdiContentCopy, titre: 'Copier la CdM', clic: () => copyText(rawText.value, 'CdM copiée') },
])

// Lien vers une fiche : /bestiaire?nom=Gobelin&age=Jeune
const route = useRoute()
watch(() => [route.query.nom, route.query.age], ([nom, age]) => { if (nom && age) selected.value = { nom: `${nom} [${age}]` } }, { immediate: true })

onMounted(async () => {
  try { count.value = await getCdmCount() } catch { /* facultatif */ }
})
</script>

<style scoped>
.bestiaire { max-width: 920px; }
.intro { margin-bottom: 20px; }
.count {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 10px;
  border-radius: 99px;
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
  font-weight: 600;
  font-size: 0.85rem;
}
.search :deep(.v-field) { font-size: 1.05rem; }
.recent { margin-top: 10px; display: flex; flex-wrap: wrap; align-items: center; }
.result { padding: 20px; }
.result-head { display: flex; align-items: center; gap: 16px; margin-bottom: 20px; flex-wrap: wrap; }
.result-title { font-size: 1.35rem; font-weight: 750; line-height: 1.2; }
.min-w-0 { min-width: 0; }
.stats {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 10px;
  margin-bottom: 20px;
}
.stat {
  background: rgb(var(--v-theme-surface-light));
  border-radius: 12px;
  padding: 10px 12px;
}
.stat-label { font-size: 0.74rem; text-transform: uppercase; letter-spacing: 0.05em; opacity: 0.6; }
.stat-value { font-weight: 700; font-size: 1.05rem; font-variant-numeric: tabular-nums; }
.facts {
  display: grid;
  grid-template-columns: minmax(180px, max-content) 1fr;
  gap: 8px 20px;
  align-items: center;
}
.facts dt { opacity: 0.65; }
.facts dd { margin: 0; font-weight: 550; }
.placeholder { padding-top: 32px; }
@media (max-width: 599px) {
  .facts { grid-template-columns: 1fr auto; }
  .facts dd.capa-dd { grid-column: 1 / -1; margin-bottom: 4px; }
  .stats { grid-template-columns: repeat(2, 1fr); }
}
</style>
