<template>
  <div class="page stats">
    <h1 class="page-title d-none d-md-block">Mes stats</h1>
    <div class="page-subtitle mb-4">
      {{ session.user?.nom }}<template v-if="data?.total.n"> : {{ fmt(data.total.n) }} événement{{ data.total.n > 1 ? 's' : '' }} traité{{ data.total.n > 1 ? 's' : '' }} depuis le {{ jourLong(data.total.depuis) }}</template>. Visible de vous seul.
    </div>

    <PeriodePicker v-model="periode" />
    <div class="text-body-small text-medium-emphasis mt-2 mb-4 compare">
      <template v-if="data && !loading">Comparé à la période {{ range(data.precedente.debut, data.precedente.fin) }}</template>
    </div>
    <v-alert v-if="error" type="error" variant="tonal" class="mb-4">{{ error }}</v-alert>

    <template v-if="data">
      <h2 class="section">Chasse</h2>
      <div class="cards">
        <StatCard label="Monstres tués" :stat="c.tues" v-bind="commun" :note="place('tues')" />
        <StatCard label="Monstre préféré" :value="data.tues[0]?.nom || 'Aucun'" :note="data.tues[0] ? `${fmt(data.tues[0].n)} tué${data.tues[0].n > 1 ? 's' : ''}` : ''" :loading="loading" />
        <StatCard label="Plus gros gibier" :value="data.gibier?.nom || 'Aucun'" :note="data.gibier ? `Niveau ${data.gibier.niveau} environ` : ''" :loading="loading" />
        <StatCard label="Mes décès" :stat="c.morts" v-bind="commun" inverse />
        <StatCard label="Bête noire" :value="data.tueurs[0]?.nom || 'Aucune'" :note="data.tueurs[0] ? `${fmt(data.tueurs[0].n)} décès` : 'Aucun décès sur la période'" :loading="loading" />
      </div>

      <h2 class="section">Combat</h2>
      <div class="cards">
        <StatCard label="Dégâts infligés" unit="PV" :stat="c.degats" v-bind="commun" :note="place('degats')" />
        <StatCard label="Dégâts subis" unit="PV" :stat="c.subis" v-bind="commun" inverse />
        <StatCard label="Plus gros coup porté" v-bind="coup(data.coup)" :loading="loading" />
        <StatCard label="Plus gros coup reçu" v-bind="coup(data.recu)" :loading="loading" />
        <StatCard label="PX gagnés" :stat="c.px" v-bind="commun" :note="place('px')" />
      </div>

      <h2 class="section">Ma chance</h2>
      <div class="cards"><StatCard v-for="t in chance" :key="t.label" v-bind="t" :loading="loading" /></div>

      <h2 class="section">Mes habitudes</h2>
      <div class="cards">
        <StatCard label="Événements" :stat="c.evts" v-bind="commun" />
        <StatCard label="DLA dépassées" :stat="c.dla_depassees" v-bind="commun" inverse />
        <StatCard v-if="data.serie" label="Plus longue série" :value="data.serie.jours" :unit="data.serie.jours > 1 ? 'jours de suite' : 'jour'" :note="`Une DLA activée chaque jour, du ${jourLong(data.serie.debut)} au ${jourLong(data.serie.fin)}`" />
      </div>
      <div class="duo">
        <BarList title="Mes capacités les plus utilisées" note="Nombre d'utilisations connues par mail, et votre maîtrise." :items="capas" />
        <BarList title="Mes victimes" :items="data.tues" empty="Aucun monstre tué sur cette période." />
        <BarChart
          title="Mes événements dans le temps" unit="événements" :points="points(data.courbe, vue.gran)" :selected="data.periode.debut.slice(0, 10)"
          :average="data.moyenne_sur ? c.evts[2] / data.moyenne_sur : 0" note="La dernière barre est la période en cours."
        />
        <BarChart title="Mes heures de jeu" unit="DLA activées" :points="pointsHeures(data.heures)" note="DLA activées à chaque heure de la journée." />
      </div>
    </template>
    <v-progress-linear v-else-if="loading" indeterminate color="primary" />
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import PeriodePicker from '../components/PeriodePicker.vue'
import StatCard from '../components/StatCard.vue'
import BarList from '../components/BarList.vue'
import BarChart from '../components/BarChart.vue'
import { getMesStats } from '../lib/api'
import { session } from '../lib/session'
import { fmt, pct, points, pointsHeures, range, jourLong, rang } from '../lib/stats'
import { useStats } from '../lib/useStats'

const periode = ref({ gran: 'mois', debut: null })
const { data, loading, error } = useStats(() => getMesStats(periode.value), periode)
const vue = ref(periode.value)   // période des chiffres affichés : elle ne change qu'avec eux
watch(data, () => { vue.value = periode.value })
const commun = computed(() => ({ gran: vue.value.gran, loading: loading.value, sur: data.value.moyenne_sur }))
const c = computed(() => data.value.chiffres)

// Place parmi les trõlls actifs ; rien sans activité
function place (cle) {
  const r = data.value.rangs?.[cle]
  return r && c.value[cle][0] > 0 ? `${rang(r[0])} sur ${fmt(r[1])} trõlls (top ${Math.max(1, Math.ceil((100 * r[0]) / r[1]))} %)` : ''
}
const coup = (r) => (r ? { value: fmt(r.pv), unit: 'PV', note: `${r.nom}, le ${jourLong(r.jour)}` } : { value: 'Aucun' })
const chance = computed(() => [
  ['Attaques que j\'esquive', 'def_esq', 'def', 'reçues'],
  ['Pouvoirs auxquels je résiste', 'pouv_resi', 'pouv', 'reçus'],
  ['Mes attaques qui touchent', 'att_esq', 'att', 'portées', true],
  ['Mes sortilèges qui passent', 'sorts_resi', 'sorts', 'lancés', true],
].map(([label, a, b, quoi, contraire]) => {
  const p = (x, y) => { const v = pct(x, y); return v === null ? null : contraire ? 100 - v : v }
  const moi = p(c.value[a][0], c.value[b][0]); const tous = p(data.value.tous[a], data.value.tous[b])
  return { label, value: moi === null ? 'Aucun' : moi + ' %', note: `${tous === null ? '' : `Tous les trõlls : ${tous} %. `}${fmt(c.value[b][0])} ${quoi}.` }
}))
const capas = computed(() => data.value.capas.map((x) => ({ ...x, detail: x.maitrise ? `(maîtrise ${x.maitrise} %)` : '' })))
</script>

<style scoped>
.compare { min-height: 1.5em; }
</style>
