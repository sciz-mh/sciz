<template>
  <div class="landing">
    <header class="landing-top">
      <div class="d-flex align-center ga-2">
        <img :src="logo" alt="" class="top-logo">
        <span class="top-name">SCIZ</span>
      </div>
      <v-btn variant="text" :icon="themeIcon" :aria-label="'Thème : ' + themeLabel" @click="cycleTheme" />
    </header>

    <section class="hero">
      <img :src="logo" alt="Logo SCIZ : une chauve-souris" class="hero-logo">
      <h1 class="hero-title">Les chauves-souris de vos trõlls,<br class="d-none d-sm-inline"> rassemblées et partagées.</h1>
      <p class="hero-text">
        <strong>SCIZ</strong>, le <em>Système de Chauve-souris Interdimensionnel pour Zhumains</em>, collecte les notifications
        envoyées par <a href="https://www.mountyhall.com/" target="_blank" rel="noopener">MountyHall</a> à chaque trõll,
        les conserve et les partage avec votre groupe de chasse.
      </p>

      <v-alert v-if="errorMessage" type="error" variant="tonal" class="hero-alert text-left" :text="errorMessage" closable />
      <v-alert v-else-if="route.query.expired" type="info" variant="tonal" class="hero-alert text-left" text="Votre session a expiré. Reconnectez-vous pour continuer." closable />

      <div class="d-flex flex-column flex-sm-row ga-3 justify-center mt-6">
        <v-btn color="primary" size="x-large" href="/api/login" :prepend-icon="mdiLogin" class="px-8" @click="loggingIn = true" :loading="loggingIn">
          Se connecter avec MountyHall
        </v-btn>
      </div>
      <p class="text-body-small text-medium-emphasis mt-3">
        Connexion sécurisée par MountyHall : SCIZ ne voit jamais votre mot de passe.
      </p>
    </section>

    <section class="features">
      <div v-for="f in features" :key="f.title" class="feature">
        <div class="feature-icon"><v-icon :icon="f.icon" size="26" /></div>
        <h2 class="feature-title">{{ f.title }}</h2>
        <p class="feature-text">{{ f.text }}</p>
      </div>
    </section>

    <section class="integrations">
      <div class="section-title mb-4 text-center">Vos notifications, aussi sur</div>
      <div class="d-flex justify-center flex-wrap ga-6">
        <div v-for="i in integrations" :key="i.name" class="integration">
          <img :src="image(i.img)" :alt="''" class="integration-logo">
          <span>{{ i.name }}</span>
        </div>
      </div>
    </section>

    <footer class="landing-footer">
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
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { mdiLogin, mdiEmailFastOutline, mdiAccountGroupOutline, mdiBookOpenPageVariantOutline, mdiForumOutline, mdiGithub, mdiAccountOutline, mdiWhiteBalanceSunny, mdiWeatherNight, mdiThemeLightDark } from '@mdi/js'
import { image } from '../lib/images'
import { prefs } from '../lib/prefs'

const route = useRoute()
const logo = image('logo')
const year = new Date().getFullYear()
const loggingIn = ref(false)

const ERRORS = {
  1: "L'authentification MountyHall a échoué. Réessayez.",
  2: "Une erreur interne est survenue pendant l'authentification MountyHall.",
  3: "MountyHall n'a pas renvoyé de jeton d'accès.",
  4: "MountyHall n'a pas renvoyé les informations de votre trõll.",
}
const errorMessage = computed(() => {
  const e = route.query.error
  if (!e) return null
  return ERRORS[e] || "Une erreur inconnue est survenue pendant l'authentification MountyHall."
})

const features = [
  { icon: mdiEmailFastOutline, title: 'Tout est rassemblé', text: 'Combats, CdM, analyses, trésors, portails… chaque notification reçue par votre trõll est lue, classée et conservée.' },
  { icon: mdiAccountGroupOutline, title: 'Partagé en coterie', text: 'Créez des coteries pour votre groupe de chasse et choisissez ce que vous partagez : événements, profil, vue.' },
  { icon: mdiBookOpenPageVariantOutline, title: 'Un bestiaire commun', text: 'Toutes les connaissances des monstres partagées par la communauté, consolidées monstre par monstre.' },
]

const integrations = [
  { name: 'Discord', img: 'logo-discord' },
  { name: 'Miaou', img: 'logo-miaou' },
  { name: 'Mountyzilla', img: 'logo-mountyzilla' },
]

const links = [
  { label: 'Forum MountyHall', href: 'https://www.mountyhall.com/Forum/display_topic_threads.php?ForumID=21&TopicID=173262', icon: mdiForumOutline },
  { label: 'Salon Miaou', href: 'https://miaou.dystroy.org/2603?SCIZ', icon: mdiForumOutline },
  { label: 'Code source', href: 'https://github.com/sciz-mh/sciz', icon: mdiGithub },
  { label: 'Le trõll créateur', href: 'https://games.mountyhall.com/mountyhall/View/PJView.php?ai_IDPJ=104126', icon: mdiAccountOutline },
]

const ORDER = ['system', 'light', 'dark']
const themeIcon = computed(() => ({ light: mdiWhiteBalanceSunny, dark: mdiWeatherNight, system: mdiThemeLightDark })[prefs.mode])
const themeLabel = computed(() => ({ light: 'clair', dark: 'sombre', system: 'automatique' })[prefs.mode])
const cycleTheme = () => { prefs.mode = ORDER[(ORDER.indexOf(prefs.mode) + 1) % ORDER.length] }
</script>

<style scoped>
.landing {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background:
    radial-gradient(1200px 500px at 50% -120px, rgba(var(--v-theme-primary), 0.14), transparent 70%),
    rgb(var(--v-theme-background));
}
.landing-top {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16px 24px;
  max-width: 1100px; width: 100%; margin: 0 auto;
}
.top-logo { width: 38px; }
.top-name { font-weight: 800; letter-spacing: 0.08em; }
.hero {
  text-align: center;
  max-width: 760px;
  margin: 0 auto;
  padding: 40px 24px 24px;
}
.hero-logo { width: min(260px, 60vw); filter: drop-shadow(0 12px 24px rgba(0, 0, 0, 0.12)); }
.hero-title {
  font-size: clamp(1.7rem, 4.4vw, 2.7rem);
  line-height: 1.15;
  font-weight: 800;
  letter-spacing: -0.02em;
  margin: 24px 0 16px;
}
.hero-text { font-size: 1.08rem; line-height: 1.6; opacity: 0.85; }
.hero-alert { max-width: 560px; margin: 24px auto 0; }
.features {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 20px;
  max-width: 1040px;
  width: 100%;
  margin: 40px auto 0;
  padding: 0 24px;
}
.feature {
  background: rgb(var(--v-theme-surface));
  border: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 16px;
  padding: 24px;
}
.feature-icon {
  width: 48px; height: 48px; border-radius: 12px;
  display: grid; place-items: center;
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
  margin-bottom: 14px;
}
.feature-title { font-size: 1.08rem; font-weight: 700; margin-bottom: 6px; }
.feature-text { opacity: 0.78; line-height: 1.55; font-size: 0.95rem; }
.integrations { margin: 48px auto 0; padding: 0 24px; }
.integration { display: flex; align-items: center; gap: 10px; font-weight: 600; opacity: 0.85; }
.integration-logo { width: 28px; height: 28px; object-fit: contain; }
.landing-footer {
  margin-top: auto;
  padding: 48px 24px 28px;
  text-align: center;
}
.footer-legal { color: inherit; }
.footer-link { font-size: 0.9rem; text-decoration: none; display: inline-flex; align-items: center; }
</style>
