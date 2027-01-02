<template>
  <div>
    <div class="page-subtitle">
      {{ session.user?.nom }}<template v-if="data?.total.n"> : {{ fmt(data.total.n) }} événement{{ data.total.n > 1 ? 's' : '' }} traité{{ data.total.n > 1 ? 's' : '' }} depuis le {{ jourLong(data.total.depuis) }}</template>. Visible de vous seul.
    </div>

    <div class="text-body-small text-medium-emphasis mt-1 mb-4 compare">
      <template v-if="data && !loading && vue.gran === 'tout'">Depuis le {{ jourLong(data.periode.debut.slice(0, 10)) }}</template>
      <template v-else-if="data && !loading">Comparé à la période {{ range(data.precedente.debut, data.precedente.fin) }}</template>
    </div>
    <v-alert v-if="error" type="error" variant="tonal" class="mb-4">{{ error }}</v-alert>

    <template v-if="data">
      <v-tabs v-model="partie" color="primary" density="comfortable" class="mb-4">
        <v-tab value="style" :prepend-icon="mdiShape">Mon style</v-tab>
        <v-tab value="chasse" :prepend-icon="mdiSwordCross">Chasse et combat</v-tab>
        <v-tab value="habitudes" :prepend-icon="mdiClockOutline">Habitudes</v-tab>
      </v-tabs>

      <template v-if="partie === 'style'">
        <v-card v-if="styles.length" class="card-outlined pa-4 pa-sm-6 heros">
          <StyleRadar :profil="data.styles" />
          <div class="verdict">
            <div class="section-title">Votre style de jeu</div>
            <div class="d-flex align-center ga-4 my-2">
              <img :src="image(styles[0].icone)" alt="" class="embleme">
              <div><div class="titre">{{ styles[0].nom }}</div><div class="devise">{{ styles[0].devise }}</div></div>
            </div>
            <p><b>{{ fmt(data.styles[styles[0].cle][0]) }} {{ styles[0].unite }}</b> : {{ place2(styles[0]) }}.</p>
            <template v-if="styles.length > 1">
              <div class="text-body-small text-medium-emphasis mt-4 mb-2">Et aussi</div>
              <div class="d-flex flex-wrap ga-2">
                <v-chip v-for="s in styles.slice(1, 4)" :key="s.cle" size="large" variant="tonal" :title="place2(s)"><img :src="image(s.icone)" alt="" width="20" height="20" class="mr-2">{{ s.nom }}</v-chip>
              </div>
            </template>
          </div>
        </v-card>
        <v-empty-state v-else :icon="mdiShape" title="Pas encore de style" text="Aucune action connue sur cette période. Choisissez-en une autre." />
        <v-card v-if="styles.length" class="card-outlined pa-4 mt-3">
          <div class="font-weight-medium">Tous mes styles</div>
          <div class="text-body-small text-medium-emphasis mb-4">Votre place parmi les trõlls qui pratiquent chaque style sur la période. Un soigneur n'est comparé qu'à ceux qui soignent.</div>
          <StyleRangs :profil="data.styles" />
        </v-card>
        <BarList class="mt-3" title="Mes capacités les plus utilisées" note="Nombre d'utilisations connues par mail, et votre maîtrise." :items="capas" />
      </template>

      <template v-else-if="partie === 'chasse'">
      <h2 class="section mt-0">Chasse</h2>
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
      <div class="jauges">
        <v-card v-for="t in chance" :key="t.label" class="card-outlined pa-4 d-flex align-center ga-4">
          <v-progress-circular :model-value="t.moi ?? 0" :size="68" :width="7" color="primary" class="flex-shrink-0" :aria-label="t.label"><b class="taux">{{ t.moi === null ? '?' : t.moi + ' %' }}</b></v-progress-circular>
          <div><div class="font-weight-medium jauge">{{ t.label }}</div><div class="text-body-small text-medium-emphasis">{{ t.note }}</div></div>
        </v-card>
      </div>
      <div class="duo"><BarList title="Mes victimes" :items="data.tues" empty="Aucun monstre tué sur cette période." /></div>
      </template>

      <template v-else>
      <div class="cards">
        <StatCard label="Événements" :stat="c.evts" v-bind="commun" />
        <StatCard label="DLA dépassées" :stat="c.dla_depassees" v-bind="commun" inverse />
        <StatCard v-if="data.serie" label="Plus longue série" :value="data.serie.jours" :unit="data.serie.jours > 1 ? 'jours de suite' : 'jour'" :note="`Une DLA activée chaque jour, du ${jourLong(data.serie.debut)} au ${jourLong(data.serie.fin)}`" />
      </div>
      <div class="duo">
        <BarChart
          title="Mes événements dans le temps" unit="événements" :points="points(data.courbe, vue.gran)" :selected="data.periode.debut.slice(0, 10)"
          :average="data.moyenne_sur ? c.evts[2] / data.moyenne_sur : 0" note="La dernière barre est la période en cours."
        />
        <BarChart title="Mes heures de jeu" unit="DLA activées" :points="pointsHeures(data.heures)" note="DLA activées à chaque heure de la journée." />
      </div>
      </template>
    </template>
    <v-skeleton-loader v-else-if="loading" type="heading, image, article" />
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { mdiClockOutline, mdiShape, mdiSwordCross } from '@mdi/js'
import StatCard from './StatCard.vue'
import StyleRadar from './StyleRadar.vue'
import StyleRangs from './StyleRangs.vue'
import BarList from './BarList.vue'
import BarChart from './BarChart.vue'
import { getMesStats } from '../lib/api'
import { image } from '../lib/images'
import { retenu } from '../lib/prefs'
import { session } from '../lib/session'
import { fmt, pct, points, pointsHeures, range, jourLong, rang } from '../lib/stats'
import { principaux } from '../lib/styles'
import { useStats } from '../lib/useStats'

const props = defineProps({ periode: { type: Object, required: true } })
const { data, loading, error } = useStats(() => getMesStats(props.periode), () => props.periode)
const vue = ref(props.periode)   // période des chiffres affichés : elle ne change qu'avec eux
watch(data, () => { vue.value = props.periode })
const commun = computed(() => ({ gran: vue.value.gran, loading: loading.value, sur: data.value.moyenne_sur }))
const c = computed(() => data.value.chiffres)

const partie = retenu('stats.moi.partie', 'style', { valide: (p) => ['style', 'chasse', 'habitudes'].includes(p) })
const styles = computed(() => principaux(data.value.styles))
const place2 = (s) => { const v = data.value.styles[s.cle]; return v[1] === 1 ? `le meilleur des ${fmt(v[2])} trõlls qui jouent ce style` : `${rang(v[1])} sur les ${fmt(v[2])} trõlls qui jouent ce style` }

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
  return { label, moi, note: `${tous === null ? '' : `Tous les trõlls : ${tous} %. `}${fmt(c.value[b][0])} ${quoi}.` }
}))
const capas = computed(() => data.value.capas.map((x) => ({ ...x, detail: x.maitrise ? `(maîtrise ${x.maitrise} %)` : '' })))
</script>

<style scoped>
.compare { min-height: 1.5em; }
.heros { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 16px 32px; align-items: center; }
.embleme { width: 84px; height: 84px; object-fit: contain; flex: none; }
.titre { font-size: 2.1rem; font-weight: 800; line-height: 1.1; letter-spacing: -0.02em; }
.devise { margin-top: 4px; opacity: 0.75; font-style: italic; }
.jauges { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 230px), 1fr)); gap: 12px; }
.taux { font-size: 0.9rem; }
.jauge { line-height: 1.25; margin-bottom: 2px; }
@media (max-width: 800px) { .heros { grid-template-columns: minmax(0, 1fr); } .embleme { width: 60px; height: 60px; } .titre { font-size: 1.6rem; } }
</style>
