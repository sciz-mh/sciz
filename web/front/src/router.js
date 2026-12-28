import { createRouter, createWebHistory } from 'vue-router'
import { apercu, isAuthenticated, loadSession, setExpireHandler } from './lib/session'
import { setUnauthorizedHandler } from './lib/api'
import { clearSession } from './lib/session'

const routes = [
  { path: '/', name: 'accueil', component: () => import('./views/LandingView.vue'), meta: { public: true, title: 'Accueil' } },
  { path: '/voliere', name: 'voliere', component: () => import('./views/VoliereView.vue'), meta: { title: 'Volière' } },
  { path: '/carte/:id(\\d+|communautaire)?', name: 'carte', component: () => import('./views/CarteView.vue'), meta: { title: 'Carte' } },
  { path: '/bestiaire', name: 'bestiaire', component: () => import('./views/BestiaireView.vue'), meta: { title: 'Bestiaire' } },
  { path: '/trollarium', name: 'trollarium', component: () => import('./views/TrollariumView.vue'), meta: { title: 'Trollarium' } },
  { path: '/coteries/:id?', name: 'coteries', component: () => import('./views/CoteriesView.vue'), meta: { title: 'Coteries' } },
  { path: '/echos', name: 'echos', component: () => import('./views/EchosView.vue'), meta: { title: 'Échos' } },
  { path: '/stats', name: 'stats', component: () => import('./views/StatsView.vue'), meta: { title: 'Stats' } },
  { path: '/profil', name: 'profil', component: () => import('./views/ProfilView.vue'), meta: { title: 'Profil' } },
  // Anciennes adresses (favoris, liens partagés)
  { path: '/conditions', name: 'conditions', component: () => import('./views/LegalView.vue'), meta: { public: true, title: 'Conditions et confidentialité' } },
  { path: '/home', redirect: '/' },
  { path: '/voliere/carte/:id(\\d+)?', redirect: (to) => ({ name: 'carte', params: to.params, query: to.query }) },
  { path: '/event', redirect: '/voliere' },
  { path: '/admin', redirect: '/voliere' },
  { path: '/bestiary', redirect: '/bestiaire' },
  { path: '/share', redirect: '/coteries' },
  // Retour de l'authentification MountyHall : le serveur rend la page à cette adresse
  { path: '/api/login/callback', redirect: '/voliere' },
  { path: '/:pathMatch(.*)*', name: 'introuvable', component: () => import('./views/NotFoundView.vue'), meta: { public: true, title: 'Page introuvable' } },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior (to, from, saved) {
    if (saved) return saved
    // Lien vers une section (/conditions#confidentialite) : on attend le rendu de la page
    if (to.hash) return new Promise((resolve) => setTimeout(() => resolve({ el: to.hash, top: 8 }), 60))
    if (to.path === from.path) return false
    return { top: 0 }
  },
})

router.beforeEach((to) => {
  // L'aperçu dans le jeu ne montre que la carte et les échos : le reste du site s'ouvre dans un onglet
  if (apercu && isAuthenticated() && !['carte', 'echos'].includes(to.name)) {
    window.open(to.fullPath, '_blank', 'noopener')
    return false
  }
  if (!isAuthenticated()) loadSession()
  const auth = isAuthenticated()
  if (!to.meta.public && !auth) {
    return { name: 'accueil', query: to.fullPath !== '/' ? { next: to.fullPath } : {} }
  }
  if (to.name === 'accueil' && auth && !to.query.error) {
    const next = typeof to.query.next === 'string' && to.query.next.startsWith('/') ? to.query.next : '/voliere'
    return next
  }
})

router.afterEach((to) => {
  document.title = to.meta.title && to.name !== 'accueil' ? `${to.meta.title} | SCIZ` : 'SCIZ'
})

function backToLogin () {
  clearSession()
  const current = router.currentRoute.value
  if (!current.meta.public) {
    router.replace({ name: 'accueil', query: { expired: '1', next: current.fullPath } })
  }
}
setUnauthorizedHandler(backToLogin)
setExpireHandler(backToLogin)

export default router
