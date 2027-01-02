<template>
  <div class="page stats">
    <h1 class="page-title d-none d-md-block">Stats</h1>
    <v-tabs :model-value="onglet" color="primary" class="mb-4" @update:model-value="choisir">
      <v-tab value="globales">Globales</v-tab>
      <v-tab value="coterie">Ma coterie</v-tab>
      <v-tab value="moi">Mes stats</v-tab>
    </v-tabs>
    <PeriodePicker v-model="periode" class="mb-4" />
    <component :is="ONGLETS[onglet]" v-if="periode.debut !== null" :periode="periode" />
  </div>
</template>

<script setup>
// La période est commune aux trois onglets ; l'onglet et la période sont retenus
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PeriodePicker from '../components/PeriodePicker.vue'
import StatsCoterie from '../components/StatsCoterie.vue'
import StatsGlobales from '../components/StatsGlobales.vue'
import StatsMoi from '../components/StatsMoi.vue'
import { retenu } from '../lib/prefs'

const route = useRoute()
const router = useRouter()
const ONGLETS = { globales: StatsGlobales, coterie: StatsCoterie, moi: StatsMoi }
const connu = (o) => typeof o === 'string' && Object.hasOwn(ONGLETS, o)
const dernier = retenu('stats.onglet', 'globales', { valide: connu })
const onglet = computed(() => (connu(route.query.onglet) ? route.query.onglet : dernier.value))
const choisir = (o) => { if (o !== onglet.value) { dernier.value = o; router.replace({ query: { onglet: o } }) } }
const periode = ref({ gran: 'mois', debut: null })
</script>
