<template>
  <div class="landing">
    <header class="landing-top">
      <div class="d-flex align-center ga-2">
        <img :src="logo" alt="" class="top-logo" :class="{ jour }">
        <span class="top-name">SCIZ</span>
      </div>
      <ThemeToggle />
    </header>

    <section class="hero">
      <img :src="logo" alt="Logo SCIZ : une chauve-souris" class="hero-logo" :class="{ jour }">
      <h1 class="hero-title">Les chauves-souris de vos trõlls,<br class="d-none d-sm-inline"> rassemblées, partagées, cartographiées.</h1>
      <p class="hero-text">
        <strong>SCIZ</strong>, le <em>Système de Chauve-souris Interdimensionnel pour Zhumains</em>, collecte les notifications
        envoyées par <a href="https://www.mountyhall.com/" target="_blank" rel="noopener">MountyHall</a> à chaque trõll,
        les conserve et les partage avec votre groupe de chasse, puis place sur une carte du Hall tout ce que vos trõlls ont vu.
      </p>

      <v-alert v-if="errorMessage" type="error" variant="tonal" class="hero-alert text-left" :text="errorMessage" closable />
      <v-alert v-else-if="route.query.expired" type="info" variant="tonal" class="hero-alert text-left" text="Votre session a expiré. Reconnectez-vous pour continuer." closable />

      <div class="d-flex flex-column flex-sm-row ga-3 justify-center mt-6">
        <v-btn color="primary" size="x-large" href="/api/login" :prepend-icon="mdiLogin" class="connexion px-2 px-sm-8" @click="loggingIn = true" :loading="loggingIn">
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

    <AppFooter />
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { mdiLogin, mdiEmailFastOutline, mdiAccountGroupOutline, mdiBookOpenPageVariantOutline, mdiMapOutline } from '@mdi/js'
import { image } from '../lib/images'
import { iconeDuJour } from '../lib/calendrier'
import ThemeToggle from '../components/ThemeToggle.vue'
import AppFooter from '../components/AppFooter.vue'

const route = useRoute()
const jour = iconeDuJour()
const logo = image(jour ? 'jour-' + jour : 'logo')
const loggingIn = ref(false)

const ERRORS = {
  1: "L'authentification MountyHall a échoué. Réessayez.",
  2: "Une erreur interne est survenue pendant l'authentification MountyHall.",
  3: "MountyHall n'a pas renvoyé de jeton d'accès.",
  4: "MountyHall n'a pas renvoyé les informations de votre trõll.",
  5: "Vous n'avez pas autorisé SCIZ sur MountyHall. Recommencez et acceptez la demande pour vous connecter.",
  6: 'Cette demande de connexion a expiré ou a été ouverte deux fois. Recommencez, dans un seul onglet.',
}
const errorMessage = computed(() => {
  const e = route.query.error
  if (!e) return null
  return ERRORS[e] || "Une erreur inconnue est survenue pendant l'authentification MountyHall."
})

const features = [
  { icon: mdiEmailFastOutline, title: 'Tout est rassemblé', text: 'Combats, CdM, analyses, trésors, portails… chaque notification reçue par votre trõll est lue, classée et conservée.' },
  { icon: mdiAccountGroupOutline, title: 'Partagé en coterie', text: 'Créez des coteries pour votre groupe de chasse et choisissez ce que vous partagez : événements, profil, vue.' },
  { icon: mdiMapOutline, title: 'Une carte du Hall', text: 'Trõlls, monstres, trésors, lieux et pièges vus par la coterie, profondeur par profondeur : recherche, trajets en évitant les trous, diplomatie et zones annotées.' },
  { icon: mdiBookOpenPageVariantOutline, title: 'Un bestiaire commun', text: 'Toutes les connaissances des monstres partagées par la communauté, consolidées monstre par monstre.' },
]

const integrations = [
  { name: 'Discord', img: 'logo-discord' },
  { name: 'Miaou', img: 'logo-miaou' },
  { name: 'MountyHall', img: 'logo-mh' },
]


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
.top-logo.jour { margin-block: -4.75px -4.1px; }
.top-name { font-weight: 800; letter-spacing: 0.08em; }
.hero {
  text-align: center;
  max-width: 760px;
  margin: 0 auto;
  padding: 40px 24px 24px;
}
.hero-logo { width: min(260px, 60vw); filter: drop-shadow(0 12px 24px rgba(0, 0, 0, 0.12)); }
.hero-logo.jour { margin-block: calc(min(260px, 60vw) * -0.125) calc(min(260px, 60vw) * -0.108); }
.hero-title {
  font-size: clamp(1.7rem, 4.4vw, 2.5rem);
  line-height: 1.15;
  font-weight: 800;
  letter-spacing: -0.02em;
  margin: 24px 0 16px;
  text-wrap: balance;
}
.hero-text { font-size: 1.08rem; line-height: 1.6; opacity: 0.85; }
.connexion { max-width: 100%; }
.connexion :deep(.v-btn__content) { white-space: normal; }
.hero-alert { max-width: 560px; margin: 24px auto 0; }
.features {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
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
</style>
