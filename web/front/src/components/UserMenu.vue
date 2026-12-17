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

      <template v-if="groups.admin">
        <v-divider />
        <div class="section-title px-4 pt-3 pb-1">Admin : se connecter en tant que</div>
        <div class="px-4 pb-3">
          <v-autocomplete
            v-model="asUser" :items="users" item-title="label" item-value="id" :loading="usersLoading" aria-label="Trõll inscrit"
            placeholder="Nom ou numéro du trõll" no-data-text="Aucun inscrit trouvé (2 caractères au moins)" no-filter clearable density="compact" hide-details
            @update:search="searchUsers"
          />
          <v-btn v-if="asUser" color="warning" variant="flat" size="small" block class="mt-2" :loading="switching !== null" :prepend-icon="mdiIncognito" @click="switchTo({ id: asUser }, impersonate)">Se connecter pour une heure</v-btn>
        </div>
      </template>

      <v-divider />
      <v-list density="comfortable" class="py-1">
        <v-list-item :prepend-icon="mdiAccountCircleOutline" title="Mon profil" to="/profil" @click="open = false" />
        <v-list-item :prepend-icon="mdiLogout" title="Déconnexion" base-color="error" @click="logout" />
      </v-list>
    </v-card>
  </v-menu>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { mdiAccountCircleOutline, mdiIncognito, mdiLogout } from '@mdi/js'
import TrollAvatar from './TrollAvatar.vue'
import { session, clearSession } from '../lib/session'
import { oublieDesktop } from '../lib/desktop'
import { getAdminUsers, getMaisonnee, impersonate, loginAs } from '../lib/api'
import { notify } from '../lib/notify'
import { groups, resetGroups } from '../lib/coteries'

defineProps({ location: { type: String, default: 'bottom end' } })

const router = useRouter()
const open = ref(false)
const maisonnee = ref([])
const switching = ref(null)
let loaded = false

watch(open, async (v) => {
  if (!v) return
  if (loaded) return
  try {
    const res = await getMaisonnee()
    maisonnee.value = res.maisonnee || []
    loaded = true
  } catch {
    // la maisonnée est facultative : on n'affiche simplement pas la section
  }
})

// Administrateur : prendre la place d'un inscrit pour le dépanner (un bandeau permet de revenir, le serveur le note dans son journal)
const asUser = ref(null)
const users = ref([])
const usersLoading = ref(false)
let usersTimer = null
function searchUsers (q) {
  clearTimeout(usersTimer)
  if (!q || q.length < 2) return
  usersTimer = setTimeout(async () => {
    usersLoading.value = true
    try {
      users.value = (await getAdminUsers(q)).users.map((u) => ({ ...u, label: `${u.nom} (${u.id})` }))
    } catch (e) { notify.error(e.message) } finally { usersLoading.value = false }
  }, 300)
}

async function switchTo (t, login = loginAs) {
  switching.value = t.id
  try {
    await login(t.id)
    // Le serveur a déposé un nouveau cookie de session : on recharge pour repartir proprement
    window.location.assign('/voliere')
  } catch (e) {
    notify.error(e.message)
    switching.value = null
  }
}

async function logout () {
  open.value = false
  await oublieDesktop().catch(() => {})   // avant de perdre la session
  clearSession()
  resetGroups()
  router.push('/')
}
</script>

<style scoped>
.min-w-0 { min-width: 0; }
</style>
