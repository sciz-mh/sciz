<template>
  <!-- Version barre : une seule ligne discrète -->
  <div v-if="bar" class="footer-bar">
    <a v-for="l in links" :key="l.href" :href="l.href" target="_blank" rel="noopener">{{ l.label }}</a>
    <span class="sep" />
    <span>© 2019–{{ year }} SCIZ</span>
    <router-link to="/conditions">Conditions et confidentialité</router-link>
  </div>
  <footer v-else class="app-footer">
    <div class="d-flex flex-wrap justify-center ga-4">
      <a v-for="l in links" :key="l.href" :href="l.href" target="_blank" rel="noopener" class="footer-link">
        <v-icon :icon="l.icon" size="16" class="mr-1" />{{ l.label }}
      </a>
    </div>
    <div class="text-body-small text-medium-emphasis mt-3">
      2019–{{ year }} © SCIZ · Fait avec amour par Põm³ et la communauté ·
      <router-link to="/conditions" class="footer-legal">Conditions d'utilisation et confidentialité</router-link>
    </div>
  </footer>
</template>

<script setup>
import { mdiForumOutline, mdiGithub, mdiAccountOutline } from '@mdi/js'

defineProps({ bar: { type: Boolean, default: false } })

const year = new Date().getFullYear()
const links = [
  { label: 'Forum MountyHall', href: 'https://www.mountyhall.com/Forum/display_topic_threads.php?ForumID=21&TopicID=173262', icon: mdiForumOutline },
  { label: 'Salon Miaou', href: 'https://miaou.dystroy.org/2603?SCIZ', icon: mdiForumOutline },
  { label: 'Code source', href: 'https://github.com/sciz-mh/sciz', icon: mdiGithub },
  { label: 'Le trõll créateur', href: 'https://games.mountyhall.com/mountyhall/View/PJView.php?ai_IDPJ=104126', icon: mdiAccountOutline },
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
  gap: 18px;
  font-size: 0.75rem;
  white-space: nowrap;
  overflow: hidden;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.footer-bar a { color: inherit !important; text-decoration: none; }
.footer-bar a:hover { color: rgb(var(--v-theme-primary)); text-decoration: underline; }
.footer-bar .sep { width: 1px; height: 12px; background: rgba(var(--v-border-color), var(--v-border-opacity)); }
.footer-legal { color: inherit; }
.footer-link { font-size: 0.9rem; text-decoration: none; display: inline-flex; align-items: center; }
</style>
