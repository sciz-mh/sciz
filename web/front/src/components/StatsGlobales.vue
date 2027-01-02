<template>
  <div>
    <div class="page-subtitle">L'activité de tous les trõlls inscrits à SCIZ<template v-if="data?.maj">, à jour à {{ data.maj }}</template>.</div>

    <div class="text-body-small text-medium-emphasis mt-1 mb-4 compare">
      <template v-if="data && !loading && vue.gran === 'tout'">Depuis le {{ jourLong(data.periode.debut.slice(0, 10)) }}</template>
      <template v-else-if="data && !loading">Comparé à la période {{ range(data.precedente.debut, data.precedente.fin) }}</template>
    </div>
    <v-alert v-if="error" type="error" variant="tonal" class="mb-4">{{ error }}</v-alert>

    <template v-if="data">
      <v-tabs v-model="partie" color="primary" density="comfortable" class="mb-4">
        <v-tab value="styles" :prepend-icon="mdiShape">Styles de jeu</v-tab>
        <v-tab value="combat" :prepend-icon="mdiSwordCross">Monstres et combat</v-tab>
        <v-tab value="sciz" :prepend-icon="mdiChartBar">Activité</v-tab>
        <v-tab value="trolls" :prepend-icon="mdiAccountGroup">Trõlls</v-tab>
      </v-tabs>

      <template v-if="partie === 'styles'">
        <p class="mb-4">{{ fmt(data.actifs) }} trõll{{ data.actifs > 1 ? 's ont' : ' a' }} joué sur cette période. Chacun est <b>spécialiste</b> du style où il est le mieux placé parmi ceux qui le pratiquent.</p>
        <StyleCards v-model="style" :styles="data.styles">
          <template #default="{ stat }"><v-progress-linear :model-value="pct(stat.principal, data.actifs)" :max="plusGrand" color="primary" height="6" rounded class="my-1" /></template>
        </StyleCards>
        <v-card class="card-outlined pa-4 pa-sm-6 mt-3 detail">
          <img :src="image(choisi.icone)" alt="" class="embleme">
          <div>
            <div class="titre">{{ choisi.pluriel }}</div>
            <div class="devise">{{ choisi.devise }}</div>
            <p class="mt-3">{{ choisi.quoi }}.</p>
            <div class="d-flex flex-wrap ga-2 mt-3">
              <v-chip variant="tonal">{{ fmt(s.joueurs) }} pratiquant{{ s.joueurs > 1 ? 's' : '' }} ({{ pct(s.joueurs, data.actifs) || 0 }} %)</v-chip>
              <v-chip variant="tonal" color="primary">{{ fmt(s.principal) }} spécialiste{{ s.principal > 1 ? 's' : '' }} ({{ pct(s.principal, data.actifs) || 0 }} %)</v-chip>
              <v-chip variant="tonal">{{ fmt(s.joueurs ? Math.round(s.n / s.joueurs) : 0) }} {{ choisi.unite }} en moyenne</v-chip>
            </div>
          </div>
        </v-card>
        <BarList v-if="s.capas.length" :key="style" class="mt-3" title="Leurs capacités préférées" note="Nombre d'utilisations, tous trõlls confondus." :items="s.capas" />
      </template>

      <template v-else-if="partie === 'sciz'">
      <div class="cards">
        <StatCard label="Événements" :stat="data.evenements" :sur="data.evenements[3]" v-bind="commun" class="wide">
          <template #action>
            <v-select v-model="types" :items="EVENT_TYPES" item-title="label" item-value="sciz" placeholder="Tous les types" multiple density="compact" hide-details variant="plain" class="types" aria-label="Types d'événements">
              <template #selection="{ index }">
                <span v-if="index === 0" class="text-body-small">{{ types.length === 1 ? EVENT_TYPES.find((t) => t.sciz === types[0])?.label : types.length + ' types' }}</span>
              </template>
            </v-select>
          </template>
        </StatCard>
        <StatCard label="Appels MountyHall" :stat="data.appels_mh" :sur="data.appels_mh[3]" v-bind="commun" />
        <StatCard label="Maisonnées inscrites" :value="data.maisonnees" note="Total actuel" />
        <StatCard label="Coteries de groupe" :value="data.coteries" note="Total actuel" />
        <StatCard v-for="i in data.integrations" :key="i.type" :label="i.type" :logo="image('logo-' + i.type.toLowerCase())" :value="fmt(i.branchees)" unit="branchées" />
      </div>
      <div class="duo">
        <BarChart
          title="Événements dans le temps" unit="événements" :points="points(data.courbe, vue.gran)" :selected="data.periode.debut.slice(0, 10)"
          :average="data.evenements[3] ? data.evenements[2] / data.evenements[3] : 0" note="La dernière barre est la période en cours."
        />
        <BarChart title="Quand jouent les trõlls ?" unit="DLA activées" :points="pointsHeures(data.heures)" note="DLA activées à chaque heure de la journée." />
      </div>

      </template>

      <template v-else-if="partie === 'combat'">
      <h2 class="section mt-0">Monstres</h2>
      <div class="cards">
        <StatCard label="Monstres tués" :stat="c.tues" :sur="data.moyenne_sur" v-bind="commun" />
        <StatCard label="Le plus tué" :value="data.tues[0]?.nom || 'Aucun'" :note="data.tues[0] ? fmt(data.tues[0].n) + ' tués' : ''" :loading="loading" />
        <StatCard label="Décès de trõlls" :stat="c.morts" :sur="data.moyenne_sur" inverse v-bind="commun" />
      </div>
      <div class="duo">
        <BarList title="Les plus tués" :items="data.tues" />
        <BarList title="Âge des monstres tués" :items="data.ages" />
        <BarList title="Les tueurs de trõlls" :items="data.tueurs" empty="Aucun décès sur cette période." />
        <BarList title="Les plus étudiés (CdM)" :items="data.cdm" />
      </div>

      <h2 class="section">Combat</h2>
      <div class="cards">
        <StatCard label="Dégâts infligés" unit="PV" :stat="c.degats" :sur="data.moyenne_sur" v-bind="commun" />
        <StatCard label="Dégâts subis" unit="PV" :stat="c.subis" :sur="data.moyenne_sur" inverse v-bind="commun" />
        <StatCard label="PV soignés" unit="PV" :stat="c.soins" :sur="data.moyenne_sur" v-bind="commun" />
        <StatCard label="Plus gros coup" :value="data.coup ? fmt(data.coup.pv) : 'Aucun'" :unit="data.coup ? 'PV' : ''" :note="data.coup ? `${data.coup.nom}, le ${jourLong(data.coup.jour)}` : ''" :loading="loading" />
        <StatCard v-for="t in taux" :key="t.label" v-bind="t" :loading="loading" />
      </div>
      <div class="duo"><BarList title="Ce qui tue le plus" note="Cibles tuées, monstres et trõlls." :items="data.armes" /></div>
      </template>
    </template>
    <v-skeleton-loader v-else-if="loading" type="heading, image, article" />

    <template v-if="data && trolls && partie === 'trolls'">
      <div class="text-body-small text-medium-emphasis mb-3">Situation actuelle des inscrits, quelle que soit la période choisie.</div>
      <div class="cards">
        <StatCard label="Meurtres" :value="fmt(trolls.meurtres)" note="Total des inscrits dans MountyHall" />
        <StatCard label="Décès" :value="fmt(trolls.deces)" note="Total des inscrits dans MountyHall" />
      </div>
      <div class="duo">
        <BarList title="Races" :items="trolls.races" />
        <BarList title="Niveaux" :items="trolls.niveaux" />
        <BarList
          title="Qui connaît quoi ?" :items="capas" unit=" %" :full="100" :limit="12" class="plein"
          :note="`Part des trõlls qui ont la capacité, et leur maîtrise moyenne. Calculé sur ${fmt(connus)} trõlls dont SCIZ connaît le profil, sans les capacités de race ni celles données au niveau 1.`"
        >
          <template #action>
            <v-btn-toggle v-model="type" mandatory density="compact" variant="outlined" divided color="primary">
              <v-btn value="Compétence" size="small">Compétences</v-btn>
              <v-btn value="Sortilège" size="small">Sortilèges</v-btn>
            </v-btn-toggle>
            <v-select v-model="race" :items="races" density="compact" hide-details class="race" aria-label="Race" />
          </template>
        </BarList>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { mdiAccountGroup, mdiChartBar, mdiShape, mdiSwordCross } from '@mdi/js'
import StatCard from './StatCard.vue'
import StyleCards from './StyleCards.vue'
import BarList from './BarList.vue'
import BarChart from './BarChart.vue'
import { getStats, getStatsTrolls } from '../lib/api'
import { EVENT_TYPES } from '../lib/events'
import { image } from '../lib/images'
import { retenu } from '../lib/prefs'
import { fmt, pct, points, pointsHeures, range, jourLong } from '../lib/stats'
import { STYLES, styleDe } from '../lib/styles'
import { useStats } from '../lib/useStats'

const props = defineProps({ periode: { type: Object, required: true } })
const types = retenu('stats.types', [], { valide: (l) => Array.isArray(l) && l.every((t) => EVENT_TYPES.some((e) => e.sciz === t)) })
const { data, loading, error } = useStats(() => getStats({ ...props.periode, types: types.value }), [() => props.periode, types])
// Période des chiffres affichés : elle ne change qu'avec eux
const vue = ref(props.periode)
watch(data, () => { vue.value = props.periode })
const commun = computed(() => ({ gran: vue.value.gran, loading: loading.value }))
const c = computed(() => data.value.chiffres)
const partie = retenu('stats.globales.partie', 'styles', { valide: (p) => ['styles', 'combat', 'sciz', 'trolls'].includes(p) })
const style = retenu('stats.style', 'soin', { valide: styleDe })
const choisi = computed(() => styleDe(style.value))
const s = computed(() => data.value.styles[style.value])
const plusGrand = computed(() => Math.max(1, ...STYLES.map((x) => pct(data.value.styles[x.cle].principal, data.value.actifs) || 0)))

const taux = computed(() => [
  ['Attaques esquivées par les trõlls', 'def_esq', 'def', 'attaques reçues'],
  ['Attaques esquivées par leurs cibles', 'att_esq', 'att', 'attaques portées'],
  ['Pouvoirs résistés par les trõlls', 'pouv_resi', 'pouv', 'sortilèges et pouvoirs reçus'],
  ['Sortilèges résistés par leurs cibles', 'sorts_resi', 'sorts', 'sortilèges lancés'],
].map(([label, a, b, quoi]) => {
  const moy = pct(c.value[a][2], c.value[b][2])
  const p = pct(c.value[a][0], c.value[b][0])
  return { label, value: p === null ? 'Aucun' : p + ' %', note: `${moy === null ? '' : `Moyenne : ${moy} %. `}Sur ${fmt(c.value[b][0])} ${quoi}.` }
}))

const trolls = ref(null)
onMounted(() => { getStatsTrolls().then((r) => { trolls.value = r }).catch((e) => { error.value = e.message }) })
const type = retenu('stats.capas', 'Compétence', { valide: (t) => ['Compétence', 'Sortilège'].includes(t) })
const race = retenu('stats.race', '')
const races = computed(() => [{ value: '', title: 'Toutes les races' }, ...trolls.value.races.filter((r) => r.connus).map((r) => ({ value: r.nom, title: r.nom }))])
const connus = computed(() => trolls.value.races.reduce((s, r) => s + (!race.value || r.nom === race.value ? r.connus : 0), 0))
const capas = computed(() => trolls.value.capas.filter((x) => x.type === type.value).map((x) => {
  const [n, total] = Object.entries(x.races).reduce((s, [r, v]) => (!race.value || r === race.value ? [s[0] + v[0], s[1] + v[1]] : s), [0, 0])
  return { nom: x.nom, n: pct(n, connus.value) || 0, trolls: n, detail: n ? `(maîtrise ${Math.round(total / n)} %)` : '' }
}).filter((x) => x.trolls).sort((a, b) => b.trolls - a.trolls || a.nom.localeCompare(b.nom)))
</script>

<style scoped>
.types { max-width: 170px; margin-top: -6px; margin-bottom: -6px; }
.race { min-width: 170px; max-width: 200px; }
.compare { min-height: 1.5em; }
.detail { display: flex; align-items: center; gap: 24px; }
.embleme { width: 96px; height: 96px; object-fit: contain; flex: none; }
.titre { font-size: 1.8rem; font-weight: 800; line-height: 1.1; letter-spacing: -0.02em; }
.devise { margin-top: 4px; opacity: 0.75; font-style: italic; }
@media (max-width: 600px) { .detail { align-items: flex-start; gap: 14px; } .embleme { width: 52px; height: 52px; } .titre { font-size: 1.4rem; } }
</style>
