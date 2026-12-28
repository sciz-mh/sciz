<template>
  <!-- Version barre : une seule ligne discrète -->
  <div v-if="bar" class="footer-bar">
    <v-tooltip v-for="l in links" :key="l.href" :text="l.label" location="top">
      <template #activator="{ props: tip }">
        <a v-bind="tip" :href="l.href" target="_blank" rel="noopener" :aria-label="l.label" class="footer-icon">
          <img v-if="l.img" :src="l.img" alt="" class="footer-img" :class="{ round: l.round, couleur: l.couleur }">
          <v-icon v-else :icon="l.icon" size="18" />
        </a>
      </template>
    </v-tooltip>
    <span class="sep" />
    <span>© 2019-{{ year }} SCIZ</span>
    <span class="sep" />
    <router-link to="/conditions">Informations pour Zhumains</router-link>
  </div>
  <footer v-else class="app-footer">
    <div class="d-flex flex-wrap justify-center ga-4">
      <a v-for="l in links" :key="l.href" :href="l.href" target="_blank" rel="noopener" class="footer-link">
        <img v-if="l.couleur" :src="l.img" alt="" class="footer-img couleur mr-1"><v-icon v-else :icon="l.icon" size="16" class="mr-1" />{{ l.label }}
      </a>
    </div>
    <div class="text-body-small text-medium-emphasis mt-3">
      2019-{{ year }} © SCIZ | Fait avec amour par Põm³ et la communauté |
      <router-link to="/conditions" class="footer-legal">Informations pour Zhumains</router-link>
    </div>
  </footer>
</template>

<script setup>
import { mdiForumOutline, mdiGithub, mdiAccountOutline } from '@mdi/js'
import { image } from '../lib/images'

defineProps({ bar: { type: Boolean, default: false } })

const year = new Date().getFullYear()
const links = [
  { label: 'Forum MountyHall', href: 'https://www.mountyhall.com/Forum/display_topic_threads.php?ForumID=21&TopicID=173262', icon: mdiForumOutline, img: image('troll-mh'), couleur: true },
  { label: 'Salon Miaou', href: 'https://miaou.dystroy.org/2603?SCIZ', icon: mdiForumOutline, img: image('logo-miaou') },
  { label: 'Code source', href: 'https://github.com/sciz-mh/sciz', icon: mdiGithub },
  { label: 'Le trõll créateur', href: 'https://games.mountyhall.com/mountyhall/View/PJView.php?ai_IDPJ=104126', icon: mdiAccountOutline, img: 'https://games.mountyhall.com/MH_Blasons/Blason_PJ/104126', round: true },
]
</script>

<style scoped>
.app-footer {
  margin-top: auto;
  padding: 48px 24px 28px;
  text-align: center;
}
.footer-bar {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  font-size: 0.75rem;
  white-space: nowrap;
  overflow: hidden;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.footer-bar a { color: inherit !important; text-decoration: none; }
.footer-bar a:hover { color: rgb(var(--v-theme-primary)); }
.footer-bar > a:hover { text-decoration: underline; }
.footer-icon { display: inline-flex; align-items: center; opacity: 0.75; transition: opacity 0.15s; }
.footer-icon:hover { opacity: 1; }
.footer-img { width: 18px; height: 18px; object-fit: contain; }
.footer-img.couleur { width: 22px; height: 22px; }
.footer-img.round { border-radius: 50%; object-fit: cover; }
:global(.v-theme--dark .footer-bar .footer-img:not(.round, .couleur)) { filter: invert(1); }
.footer-bar .sep { width: 1px; height: 12px; background: rgba(var(--v-border-color), var(--v-border-opacity)); }
.footer-legal { color: inherit; }
.footer-link { font-size: 0.9rem; text-decoration: none; display: inline-flex; align-items: center; }
</style>
