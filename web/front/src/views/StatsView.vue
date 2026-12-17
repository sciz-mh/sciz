<template>
  <div class="page stats">
    <h1 class="page-title d-none d-md-block">Stats</h1>
    <v-tabs :model-value="onglet" color="primary" class="mb-4" @update:model-value="choisir">
      <v-tab value="globales">Globales</v-tab>
      <v-tab value="moi">Mes stats</v-tab>
    </v-tabs>
    <PeriodePicker v-model="periode" class="mb-4" />
    <component :is="onglet === 'moi' ? StatsMoi : StatsGlobales" v-if="periode.debut !== null" :periode="periode" />
  </div>
</template>

<script setup>
// La période est commune aux deux onglets
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PeriodePicker from '../components/PeriodePicker.vue'
import StatsGlobales from '../components/StatsGlobales.vue'
import StatsMoi from '../components/StatsMoi.vue'

const route = useRoute()
const router = useRouter()
const onglet = computed(() => (route.query.onglet === 'moi' ? 'moi' : 'globales'))
const choisir = (o) => { if (o !== onglet.value) router.replace({ query: o === 'moi' ? { onglet: 'moi' } : {} }) }
const periode = ref({ gran: 'mois', debut: null })
</script>
