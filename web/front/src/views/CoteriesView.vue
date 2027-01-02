<template>
  <div class="page coteries">
    <div v-if="desktop || !current" class="d-flex align-end ga-4 mb-5">
      <div>
        <h1 class="page-title d-none d-md-block">Coteries</h1>
        <div class="page-subtitle">Partagez vos chauves-souris avec votre groupe de chasse.</div>
      </div>
      <v-spacer />
      <v-btn color="primary" :prepend-icon="mdiPlus" @click="createDialog = true">Nouvelle coterie</v-btn>
    </div>

    <div v-if="groups.error && !groups.loaded" class="py-8">
      <v-empty-state :icon="mdiWifiOff" title="Impossible de charger vos coteries" :text="groups.error">
        <template #actions><v-btn color="primary" @click="reload">Réessayer</v-btn></template>
      </v-empty-state>
    </div>

    <div v-else class="layout" :class="{ 'has-detail': !!current }">
      <!-- Liste -->
      <aside v-if="desktop || !current" class="list">
        <v-card class="card-outlined">
          <div v-if="!groups.loaded" class="pa-3"><v-skeleton-loader type="list-item-avatar@4" /></div>
          <v-list v-else nav density="comfortable" class="py-2" color="primary">
            <template v-for="section in sections" :key="section.title">
              <v-list-subheader v-if="section.items.length" class="section-title">{{ section.title }}</v-list-subheader>
              <v-list-item
                v-for="c in section.items"
                :key="c.id"
                :active="current && current.id === c.id"
                :to="'/coteries/' + c.id"
                rounded="lg"
                class="mx-2"
              >
                <template #prepend>
                  <TrollAvatar :src="c.blason_uri" :name="c.nom" :seed="c.id" :size="36" rounded="md" class="mr-3" />
                </template>
                <v-list-item-title class="font-weight-medium">{{ c.nom }}</v-list-item-title>
                <v-list-item-subtitle v-if="section.kind === 'invite'">Invitation reçue</v-list-item-subtitle>
                <v-list-item-subtitle v-else-if="c.desc">{{ c.desc }}</v-list-item-subtitle>
                <template #append>
                  <span class="coterie-num ml-2">n° {{ c.id }}</span>
                  <v-badge v-if="section.kind === 'invite'" dot color="info" inline />
                </template>
              </v-list-item>
            </template>
          </v-list>
        </v-card>
        <div v-if="groups.loaded && !groups.coteries.length && !groups.invitations.length" class="text-body-medium text-medium-emphasis pa-4">
          Vous n'êtes membre d'aucune coterie de groupe. Créez-en une, puis invitez les trõlls de votre groupe de chasse.
        </div>
      </aside>

      <!-- Détail -->
      <section v-if="current" class="detail">
        <v-btn v-if="!desktop" variant="text" :prepend-icon="mdiArrowLeft" class="mb-2 ml-n2" to="/coteries">Toutes les coteries</v-btn>
        <CoterieDetail
          :key="current.id"
          :coterie="current"
          :invitation="isInvitation"
          @changed="onChanged"
          @gone="onGone"
          @create="createDialog = true"
        />
      </section>
    </div>

    <!-- Création -->
    <v-dialog v-model="createDialog" max-width="520">
      <v-card class="card-outlined">
        <v-card-title class="pt-4">Nouvelle coterie</v-card-title>
        <v-card-text>
          <div class="d-flex align-center ga-4 mb-4">
            <TrollAvatar :src="newCoterie.blason_uri" :name="newCoterie.nom || '?'" seed="new" :size="64" rounded="xl" />
            <div class="text-body-medium text-medium-emphasis">Vous en serez l'administrateur. Vous pourrez ensuite inviter d'autres trõlls.</div>
          </div>
          <v-text-field v-model="newCoterie.nom" label="Nom de la coterie" autofocus maxlength="150" counter />
          <v-text-field v-model="newCoterie.blason_uri" label="Adresse de l'image du blason (facultatif)" placeholder="https://…" />
          <v-textarea v-model="newCoterie.desc" label="Description (facultatif)" rows="2" auto-grow maxlength="250" counter />
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn @click="createDialog = false">Annuler</v-btn>
          <v-btn color="primary" variant="flat" :disabled="!newCoterie.nom.trim()" :loading="creating" @click="create">Créer</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useDisplay } from 'vuetify'
import { mdiPlus, mdiArrowLeft, mdiWifiOff } from '@mdi/js'
import TrollAvatar from '../components/TrollAvatar.vue'
import CoterieDetail from '../components/CoterieDetail.vue'
import { groups, loadGroups, retient } from '../lib/coteries'
import { createGroup } from '../lib/api'
import { prefs } from '../lib/prefs'
import { notify } from '../lib/notify'

const route = useRoute()
const router = useRouter()
const { mdAndUp } = useDisplay()
const desktop = computed(() => mdAndUp.value)

const createDialog = ref(false)
const creating = ref(false)
const newCoterie = reactive({ nom: '', blason_uri: '', desc: '' })

const sections = computed(() => [
  { title: 'Invitations', kind: 'invite', items: groups.invitations },
  { title: 'Personnelle', kind: 'perso', items: groups.perso ? [groups.perso] : [] },
  { title: 'Groupes', kind: 'group', items: groups.coteries },
])

const routeId = computed(() => (route.params.id ? Number(route.params.id) : null))
const current = computed(() => {
  if (!groups.loaded) return null
  const all = [groups.perso, ...groups.coteries, ...groups.invitations].filter(Boolean)
  if (routeId.value !== null) return all.find((c) => c.id === routeId.value) || null
  if (!desktop.value) return null
  return groups.invitations[0] || all.find((c) => c.id === prefs.coterieId) || groups.perso
})
const isInvitation = computed(() => !!current.value && groups.invitations.some((c) => c.id === current.value.id))

watch([routeId, () => groups.loaded], ([id]) => { if (id !== null) retient(id) }, { immediate: true })

// Coterie introuvable dans l'adresse : retour à la liste
watch([routeId, () => groups.loaded], () => {
  if (groups.loaded && routeId.value !== null && !current.value) router.replace('/coteries')
})

async function reload () {
  try { await loadGroups(true) } catch (e) { notify.error(e.message) }
}

async function onChanged (focusId) {
  await reload()
  if (focusId && routeId.value !== focusId) router.replace('/coteries/' + focusId)
}
async function onGone () {
  await reload()
  router.replace('/coteries')
}

async function create () {
  creating.value = true
  try {
    const res = await createGroup({ nom: newCoterie.nom.trim(), blason_uri: newCoterie.blason_uri.trim() || null, desc: newCoterie.desc.trim() || null })
    notify.success(res.message || 'Coterie créée')
    createDialog.value = false
    const before = new Set(groups.coteries.map((c) => c.id))
    await reload()
    const created = groups.coteries.find((c) => !before.has(c.id))
    Object.assign(newCoterie, { nom: '', blason_uri: '', desc: '' })
    if (created) router.push('/coteries/' + created.id)
  } catch (e) {
    notify.error(e.message)
  } finally {
    creating.value = false
  }
}

onMounted(() => { loadGroups().catch((e) => notify.error(e.message)) })
</script>

<style scoped>
.layout { display: grid; grid-template-columns: 320px 1fr; gap: 24px; align-items: start; }
.list { position: sticky; top: calc(var(--v-layout-top, 0px) + 16px); }
.detail { min-width: 0; }
@media (max-width: 959px) {
  .layout { grid-template-columns: 1fr; }
  .list { position: static; }
}
</style>
