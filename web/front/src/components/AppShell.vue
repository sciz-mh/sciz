<template>
  <!-- Bureau : menu latéral -->
  <v-navigation-drawer v-if="desktop" permanent :width="264" :rail="prefs.menuReplie" :rail-width="72" class="shell-drawer" :class="{ replie: prefs.menuReplie }" border="0">
    <div class="d-flex align-center ga-3 px-5 pt-5 pb-4">
      <img :src="logo" alt="" class="brand-logo" :class="{ jour }">
      <template v-if="!prefs.menuReplie">
        <div class="brand-name">SCIZ</div>
        <v-spacer />
        <ThemeToggle size="small" />
      </template>
    </div>
    <DateMh v-if="!prefs.menuReplie" :texte="dateMh" :jour="nomJour" :bulle="bulleMh" class="px-5 mt-n2 mb-3" />

    <v-list nav density="comfortable" class="px-3" color="primary">
      <v-list-item
        v-for="item in nav"
        :key="item.to"
        :to="item.to"
        :prepend-icon="item.icon"
        :title="prefs.menuReplie ? undefined : item.title"
        :aria-label="item.detail ? item.title + '\n' + item.detail : item.title"
        rounded="lg"
      >
        <v-tooltip v-if="prefs.menuReplie" activator="parent" location="end">{{ item.title }}<template v-if="item.badge && !item.detail"> ({{ item.badge }})</template><div v-if="item.detail" class="detail">{{ item.detail }}</div></v-tooltip>
        <v-tooltip v-else-if="item.detail" activator="parent" location="end"><div class="detail">{{ item.detail }}</div></v-tooltip>
        <span v-if="prefs.menuReplie && item.badge" class="point" />
        <span v-if="prefs.menuReplie && item.ailleurs" class="point ailleurs" />
        <template v-if="(item.badge || item.ailleurs) && !prefs.menuReplie" #append>
          <v-badge v-if="item.badge" :content="item.badge" color="primary" inline />
          <v-badge v-if="item.ailleurs" :content="item.ailleurs" color="info" inline />
        </template>
      </v-list-item>
    </v-list>

    <template #append>
      <div class="pa-3">
        <v-list-item
          :prepend-icon="prefs.menuReplie ? mdiChevronDoubleRight : mdiChevronDoubleLeft" :title="prefs.menuReplie ? undefined : 'Réduire le menu'" :aria-label="prefs.menuReplie ? 'Agrandir le menu' : 'Réduire le menu'"
          rounded="lg" density="comfortable" class="bascule mb-2" @click="prefs.menuReplie = !prefs.menuReplie"
        >
          <v-tooltip v-if="prefs.menuReplie" activator="parent" location="end">Agrandir le menu</v-tooltip>
        </v-list-item>
        <UserMenu location="end bottom">
          <template #activator="{ props: menuProps }">
            <v-list-item v-bind="menuProps" rounded="lg" class="user-chip" lines="two" :aria-label="'Compte de ' + (session.user?.nom || '')">
              <template #prepend>
                <TrollAvatar :src="session.user?.blason_uri" :name="session.user?.nom" :seed="session.user?.id" :size="34" />
              </template>
              <v-list-item-title class="font-weight-medium user-name" :title="session.user?.nom">{{ session.user?.nom }}</v-list-item-title>
              <v-list-item-subtitle>n° {{ session.user?.id }}</v-list-item-subtitle>
            </v-list-item>
          </template>
        </UserMenu>
      </div>
    </template>
  </v-navigation-drawer>

  <!-- Mobile : barre du haut + navigation du bas -->
  <v-app-bar v-else density="comfortable" flat class="shell-appbar">
    <template #prepend>
      <img :src="logo" alt="" class="brand-logo ml-2" :class="{ jour }">
    </template>
    <v-app-bar-title>
      <div class="font-weight-bold">{{ route.meta.title }}</div>
      <DateMh :texte="dateMh" :jour="nomJour" :bulle="bulleMh" />
    </v-app-bar-title>
    <template #append>
      <ThemeToggle />
      <UserMenu location="bottom end">
        <template #activator="{ props: menuProps }">
          <v-btn v-bind="menuProps" icon variant="text" :aria-label="'Compte de ' + (session.user?.nom || '')">
            <TrollAvatar :src="session.user?.blason_uri" :name="session.user?.nom" :seed="session.user?.id" :size="34" />
          </v-btn>
        </template>
      </UserMenu>
    </template>
  </v-app-bar>

  <InvitationsDialog />

  <v-main class="shell-main">
    <div v-if="session.user?.impersonatedBy" class="impersonation">
      <v-icon :icon="mdiIncognito" />
      <span>Connecté en tant que <b>{{ session.user.nom }}</b> ({{ session.user.id }}) pour le dépannage : vos actions sont faites en son nom.</span>
      <v-btn size="small" variant="flat" color="warning" :loading="leaving" @click="leave">Revenir à mon compte</v-btn>
    </div>
    <slot />
  </v-main>

  <!-- Bureau : pied de page fixe et discret (absent sur mobile) -->
  <v-footer v-if="desktop" app :height="32" class="shell-footer">
    <AppFooter bar />
  </v-footer>

  <v-bottom-navigation v-if="!desktop" grow color="primary" class="shell-bottom" :elevation="0">
    <v-btn v-for="item in nav" :key="item.to" :to="item.to" :aria-label="item.detail ? item.title + '\n' + item.detail : item.title" :title="item.detail">
      <v-badge :model-value="!!item.ailleurs" :content="item.ailleurs" color="info" floating location="top start">
        <v-badge :model-value="!!item.badge" :content="item.badge" color="primary" floating>
          <v-icon :icon="item.icon" />
        </v-badge>
      </v-badge>
      <span>{{ item.short || item.title }}</span>
    </v-btn>
  </v-bottom-navigation>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useDisplay } from 'vuetify'
import { mdiChevronDoubleLeft, mdiChevronDoubleRight, mdiBat, mdiBookOpenPageVariantOutline, mdiCardAccountDetailsStarOutline, mdiAccountGroupOutline, mdiAccountCircleOutline, mdiIncognito, mdiChartBar, mdiMapOutline, mdiBullhornOutline } from '@mdi/js'
import TrollAvatar from './TrollAvatar.vue'
import UserMenu from './UserMenu.vue'
import ThemeToggle from './ThemeToggle.vue'
import AppFooter from './AppFooter.vue'
import InvitationsDialog from './InvitationsDialog.vue'
import { session } from '../lib/session'
import { stopImpersonation } from '../lib/api'
import { notify } from '../lib/notify'
import { chargeNonLus, groupeEnCours, groups, loadGroups, resumeEchos } from '../lib/coteries'
import { image } from '../lib/images'
import { prefs } from '../lib/prefs'
import { iconeDuJour, nomDuJour, texteDateMh, texteProchainMundidey } from '../lib/calendrier'
import DateMh from './DateMh.vue'

const route = useRoute()
const { mdAndUp } = useDisplay()
const desktop = computed(() => mdAndUp.value)
// shortcut: calculé au chargement de la page, une page ouverte à minuit garde l'icône et la date de la veille
const jour = iconeDuJour()
const logo = image(jour ? 'jour-' + jour : 'logo')
const dateMh = texteDateMh()
const nomJour = nomDuJour()
const bulleMh = texteProchainMundidey()

// Rouge : dans la coterie choisie sur la page Échos ; bleu : dans une autre
const echos = computed(() => resumeEchos(groupeEnCours.value))
const nav = computed(() => [
  { to: '/voliere', title: 'Volière', icon: mdiBat },
  { to: '/carte', title: 'Carte', icon: mdiMapOutline },
  { to: '/bestiaire', title: 'Bestiaire', icon: mdiBookOpenPageVariantOutline },
  { to: '/trollarium', title: 'Trollarium', icon: mdiCardAccountDetailsStarOutline },
  { to: '/echos', title: 'Échos', icon: mdiBullhornOutline, badge: echos.value.ici || null, ailleurs: echos.value.ailleurs || null, detail: echos.value.detail || undefined },
  { to: '/coteries', title: 'Coteries', icon: mdiAccountGroupOutline, badge: groups.invitations.length || null },
  { to: '/stats', title: 'Stats', icon: mdiChartBar },
  { to: '/profil', title: 'Profil', icon: mdiAccountCircleOutline },
])

onMounted(() => { loadGroups().catch(() => {}); chargeNonLus().catch(() => {}) })

const leaving = ref(false)
async function leave () {
  leaving.value = true
  try {
    await stopImpersonation()
    window.location.assign('/voliere')
  } catch (e) {
    notify.error(e.message)
    leaving.value = false
  }
}
</script>

<style scoped>
.shell-drawer {
  background: rgb(var(--v-theme-surface)) !important;
  border-right: thin solid rgba(var(--v-border-color), var(--v-border-opacity)) !important;
}
.brand-logo { width: 44px; height: auto; display: block; }
/* Icône du jour : 60 px de plus en haut et 52 en bas sur 480 de large, qui débordent sans pousser la barre */
.brand-logo.jour { margin-block: -5.5px -4.8px; }
.brand-name { font-weight: 800; font-size: 1.3rem; letter-spacing: 0.08em; line-height: 1.1; }
.user-name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: 0.95rem; }
.user-chip { padding-inline: 10px !important; }
.user-chip :deep(.v-list-item__prepend > .v-list-item__spacer) { width: 10px; }
.user-chip { border: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.bascule { opacity: 0.75; }
.bascule, .shell-drawer :deep(.v-list--nav .v-list-item) { padding-inline: 12px; }
.point { position: absolute; top: 8px; right: 8px; width: 8px; height: 8px; border-radius: 99px; background: rgb(var(--v-theme-primary)); }
.point.ailleurs { right: auto; left: 8px; background: rgb(var(--v-theme-info)); }
.detail { white-space: pre-line; }
.replie .brand-logo { width: 40px; margin-inline: -4px; }
.replie .brand-logo.jour { margin-block: -5px -4.3px; }
.replie .user-chip { padding-inline: 6px !important; }
.replie .user-chip :deep(.v-list-item__prepend > .v-list-item__spacer) { width: 0; }
.shell-appbar {
  background: rgb(var(--v-theme-surface)) !important;
  border-bottom: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.shell-bottom {
  border-top: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  padding-bottom: env(safe-area-inset-bottom);
}
/* Plus d'entrées que de place : la barre défile de gauche à droite */
.shell-bottom :deep(.v-bottom-navigation__content) { overflow-x: auto; justify-content: flex-start; scrollbar-width: none; }
.shell-bottom :deep(.v-badge__badge) { bottom: calc(100% - 10px) !important; }
.shell-bottom :deep(.v-btn) { min-width: 68px !important; flex: 1 0 auto; padding: 0 4px; }
.shell-bottom :deep(.v-btn__content > span) { font-size: 0.68rem; white-space: nowrap; }
.shell-main { min-height: 100vh; }
.shell-footer {
  background: rgb(var(--v-theme-surface)) !important;
  border-top: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  padding: 0 16px;
}
.impersonation {
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
  padding: 8px 16px; background: rgba(var(--v-theme-warning), 0.15); border-bottom: 2px solid rgb(var(--v-theme-warning));
}
.impersonation span { flex: 1 1 260px; }
</style>
