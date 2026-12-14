<template>
  <!-- Bureau : menu latéral -->
  <v-navigation-drawer v-if="desktop" permanent :width="248" class="shell-drawer" border="0">
    <div class="d-flex align-center ga-3 px-5 pt-5 pb-4">
      <img :src="logo" alt="" class="brand-logo">
      <div class="brand-name">SCIZ</div>
      <v-spacer />
      <ThemeToggle size="small" />
    </div>

    <v-list nav density="comfortable" class="px-3" color="primary">
      <v-list-item
        v-for="item in nav"
        :key="item.to"
        :to="item.to"
        :prepend-icon="item.icon"
        :title="item.title"
        rounded="lg"
      >
        <template v-if="item.badge" #append>
          <v-badge :content="item.badge" color="primary" inline />
        </template>
      </v-list-item>
    </v-list>

    <template #append>
      <div class="pa-3">
        <UserMenu location="end bottom">
          <template #activator="{ props: menuProps }">
            <v-list-item v-bind="menuProps" rounded="lg" class="user-chip" lines="two">
              <template #prepend>
                <TrollAvatar :src="session.user?.blason_uri" :name="session.user?.nom" :seed="session.user?.id" :size="34" />
              </template>
              <v-list-item-title class="font-weight-medium user-name" :title="session.user?.nom">{{ session.user?.nom }}</v-list-item-title>
              <v-list-item-subtitle>n° {{ session.user?.id }}</v-list-item-subtitle>
              <template #append>
                <v-icon :icon="mdiUnfoldMoreHorizontal" size="small" />
              </template>
            </v-list-item>
          </template>
        </UserMenu>
      </div>
    </template>
  </v-navigation-drawer>

  <!-- Mobile : barre du haut + navigation du bas -->
  <v-app-bar v-else density="comfortable" flat class="shell-appbar">
    <template #prepend>
      <img :src="logo" alt="" class="brand-logo ml-2">
    </template>
    <v-app-bar-title class="font-weight-bold">{{ route.meta.title }}</v-app-bar-title>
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

  <v-main class="shell-main">
    <div class="shell-page">
      <div class="shell-content"><slot /></div>
      <AppFooter compact />
    </div>
  </v-main>

  <v-bottom-navigation v-if="!desktop" grow color="primary" class="shell-bottom" :elevation="0">
    <v-btn v-for="item in nav" :key="item.to" :to="item.to" :aria-label="item.title">
      <v-badge v-if="item.badge" :content="item.badge" color="primary" floating>
        <v-icon :icon="item.icon" />
      </v-badge>
      <v-icon v-else :icon="item.icon" />
      <span>{{ item.short || item.title }}</span>
    </v-btn>
  </v-bottom-navigation>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useDisplay } from 'vuetify'
import { mdiBat, mdiBookOpenPageVariantOutline, mdiAccountGroupOutline, mdiAccountCircleOutline, mdiUnfoldMoreHorizontal } from '@mdi/js'
import TrollAvatar from './TrollAvatar.vue'
import UserMenu from './UserMenu.vue'
import ThemeToggle from './ThemeToggle.vue'
import AppFooter from './AppFooter.vue'
import { session } from '../lib/session'
import { groups, loadGroups } from '../lib/coteries'
import { image } from '../lib/images'

const route = useRoute()
const { mdAndUp } = useDisplay()
const desktop = computed(() => mdAndUp.value)
const logo = image('logo')

const nav = computed(() => [
  { to: '/voliere', title: 'Volière', icon: mdiBat },
  { to: '/bestiaire', title: 'Bestiaire', icon: mdiBookOpenPageVariantOutline },
  { to: '/coteries', title: 'Coteries', icon: mdiAccountGroupOutline, badge: groups.invitations.length || null },
  { to: '/profil', title: 'Profil', icon: mdiAccountCircleOutline },
])

onMounted(() => { loadGroups().catch(() => {}) })
</script>

<style scoped>
.shell-drawer {
  background: rgb(var(--v-theme-surface)) !important;
  border-right: thin solid rgba(var(--v-border-color), var(--v-border-opacity)) !important;
}
.brand-logo { width: 44px; height: auto; display: block; }
.brand-name { font-weight: 800; font-size: 1.3rem; letter-spacing: 0.08em; line-height: 1.1; }
.user-name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: 0.95rem; }
.user-chip { padding-inline: 10px !important; }
.user-chip :deep(.v-list-item__prepend > .v-list-item__spacer) { width: 10px; }
.user-chip :deep(.v-list-item__append) { margin-inline-start: 4px; }
.user-chip :deep(.v-list-item__append > .v-icon) { margin-inline-start: 0; }
.user-chip { border: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.shell-appbar {
  background: rgb(var(--v-theme-surface)) !important;
  border-bottom: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.shell-bottom {
  border-top: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  padding-bottom: env(safe-area-inset-bottom);
}
.shell-main { min-height: 100vh; }
.shell-page { display: flex; flex-direction: column; min-height: 100%; }
.shell-content { flex: 1 0 auto; }
</style>
