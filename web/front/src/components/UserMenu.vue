<template>
  <v-menu v-model="open" :location="location" :close-on-content-click="false" offset="8">
    <template #activator="slotProps">
      <slot name="activator" v-bind="slotProps" />
    </template>
    <v-card min-width="280" max-width="340" class="card-outlined" rounded="lg">
      <div class="d-flex align-center ga-3 pa-4">
        <TrollAvatar :src="session.user?.blason_uri" :name="session.user?.nom" :seed="session.user?.id" :size="44" />
        <div class="min-w-0">
          <div class="font-weight-bold text-truncate">{{ session.user?.nom }}</div>
          <div class="text-body-small text-medium-emphasis">Trõll n° {{ session.user?.id }}</div>
        </div>
      </div>

      <template v-if="maisonnee.length">
        <v-divider />
        <div class="section-title px-4 pt-3 pb-1">Changer de trõll</div>
        <v-list density="compact" class="py-1">
          <v-list-item
            v-for="t in maisonnee"
            :key="t.id"
            :disabled="switching !== null"
            @click="switchTo(t)"
          >
            <template #prepend>
              <TrollAvatar :src="t.blason_uri" :name="t.nom" :seed="t.id" :size="28" class="mr-3" />
            </template>
            <v-list-item-title>{{ t.nom }}</v-list-item-title>
            <template #append>
              <v-progress-circular v-if="switching === t.id" indeterminate size="16" width="2" />
              <span v-else class="text-body-small text-medium-emphasis">{{ t.id }}</span>
            </template>
          </v-list-item>
        </v-list>
      </template>

      <v-divider />
      <div class="px-4 pt-3 pb-3">
        <div class="section-title pb-2">Apparence</div>
        <v-btn-toggle v-model="prefs.mode" mandatory density="comfortable" variant="outlined" divided rounded="lg" class="w-100 theme-toggle">
          <v-btn value="light" :prepend-icon="mdiWhiteBalanceSunny">Clair</v-btn>
          <v-btn value="dark" :prepend-icon="mdiWeatherNight">Sombre</v-btn>
          <v-btn value="system" :prepend-icon="mdiThemeLightDark">Auto</v-btn>
        </v-btn-toggle>
      </div>

      <v-divider />
      <v-list density="comfortable" class="py-1">
        <v-list-item :prepend-icon="mdiAccountCircleOutline" title="Mon profil" to="/profil" @click="open = false" />
        <v-list-item :prepend-icon="mdiShieldLockOutline" title="Conditions et confidentialité" to="/conditions" @click="open = false" />
        <v-list-item :prepend-icon="mdiLogout" title="Déconnexion" base-color="error" @click="logout" />
      </v-list>
    </v-card>
  </v-menu>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { mdiWhiteBalanceSunny, mdiWeatherNight, mdiThemeLightDark, mdiAccountCircleOutline, mdiLogout, mdiShieldLockOutline } from '@mdi/js'
import TrollAvatar from './TrollAvatar.vue'
import { session, clearSession } from '../lib/session'
import { prefs } from '../lib/prefs'
import { getMaisonnee, loginAs } from '../lib/api'
import { notify } from '../lib/notify'
import { resetGroups } from '../lib/coteries'

defineProps({ location: { type: String, default: 'bottom end' } })

const router = useRouter()
const open = ref(false)
const maisonnee = ref([])
const switching = ref(null)
let loaded = false

watch(open, async (v) => {
  if (!v || loaded) return
  try {
    const res = await getMaisonnee()
    maisonnee.value = res.maisonnee || []
    loaded = true
  } catch {
    // la maisonnée est facultative : on n'affiche simplement pas la section
  }
})

async function switchTo (t) {
  switching.value = t.id
  try {
    await loginAs(t.id)
    // Le serveur a déposé un nouveau cookie de session : on recharge pour repartir proprement
    window.location.assign('/voliere')
  } catch (e) {
    notify.error(e.message)
    switching.value = null
  }
}

function logout () {
  open.value = false
  clearSession()
  resetGroups()
  router.push('/')
}
</script>

<style scoped>
.theme-toggle .v-btn { flex: 1 1 0; }
.min-w-0 { min-width: 0; }
</style>
