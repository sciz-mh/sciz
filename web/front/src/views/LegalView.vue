<template>
  <div class="legal">
    <header class="legal-header">
      <router-link to="/" class="brand">
        <img :src="image('logo')" alt="" width="40" height="24" class="brand-logo">
        <span>SCIZ</span>
      </router-link>
      <v-btn v-if="isAuthenticated()" variant="text" to="/voliere">Retour à la volière</v-btn>
      <v-btn v-else variant="text" to="/">Retour à l'accueil</v-btn>
    </header>

    <main class="legal-main">
      <h1 class="legal-title">Conditions d'utilisation et confidentialité</h1>
      <p class="text-medium-emphasis">Mise à jour : {{ UPDATED }}</p>

      <nav class="toc card-outlined" aria-label="Sommaire">
        <a v-for="s in toc" :key="s.id" :href="'#' + s.id" :class="{ sub: s.sub }" @click.prevent="go(s.id)">{{ s.title }}</a>
      </nav>

      <section>
        <h2 id="conditions"><a href="#conditions" class="anchor" aria-label="Lien vers cette section" @click.prevent="go('conditions')">#</a>Conditions d'utilisation</h2>
        <p>SCIZ est un outil communautaire, gratuit et open source, pour les joueurs de <a href="https://www.mountyhall.com/" target="_blank" rel="noopener">MountyHall</a>. Il n'est affilié ni à MountyHall ni à Discord.</p>
        <ul>
          <li>On se connecte avec son compte MountyHall. Vous restez responsable de l'usage de votre compte, des coteries que vous créez et des intégrations que vous activez.</li>
          <li>Utilisez SCIZ dans le respect des règles de MountyHall et de Discord. Ne tentez pas de perturber le service ni d'accéder aux données d'autres joueurs.</li>
          <li>Le service est fourni tel quel, sans garantie de disponibilité. Il peut évoluer ou s'arrêter.</li>
          <li>Vous pouvez supprimer votre compte à tout moment depuis la page Profil.</li>
          <li>Ces conditions peuvent être modifiées ; la date de mise à jour figure en haut de cette page.</li>
        </ul>
      </section>

      <section>
        <h2 id="confidentialite"><a href="#confidentialite" class="anchor" aria-label="Lien vers cette section" @click.prevent="go('confidentialite')">#</a>Politique de confidentialité</h2>
        <p>SCIZ ne collecte que ce qui est nécessaire à son fonctionnement. Pas de publicité, pas de revente, pas de profilage.</p>

        <h3 id="donnees"><a href="#donnees" class="anchor" aria-label="Lien vers cette section" @click.prevent="go('donnees')">#</a>Données collectées</h3>
        <ul>
          <li>L'identité de jeu transmise par MountyHall à la connexion : numéro, nom, niveau, race, blason et guilde de votre trõll.</li>
          <li>Les notifications MountyHall que vous faites suivre à votre adresse SCIZ, et les informations de jeu qui en sont extraites (combats, CdM, trésors, etc.).</li>
          <li>Si vous les renseignez : votre courriel, et votre mot de passe d'application MountyHall, utilisé pour appeler les scripts publics de MountyHall en votre nom, avec l'historique de ces appels.</li>
          <li>Vos réglages et vos coteries : membres, partages et intégrations.</li>
        </ul>

        <h3 id="utilisation"><a href="#utilisation" class="anchor" aria-label="Lien vers cette section" @click.prevent="go('utilisation')">#</a>Utilisation et partage</h3>
        <ul>
          <li>Vos données servent uniquement à faire fonctionner SCIZ : classer et afficher vos notifications, et les partager avec vos coteries selon les réglages que vous choisissez.</li>
          <li>Les membres d'une coterie voient ce que vous y partagez. Les intégrations activées par une coterie (Discord, Miaou) reçoivent ses notifications.</li>
          <li>Si vous activez les notifications desktop, SCIZ garde l'adresse de notification de votre navigateur, jusqu'à ce que vous les désactiviez ou vous déconnectiez. Les notifications passent par le service de l'éditeur du navigateur (Google, Mozilla, Microsoft ou Apple), chiffrées : il ne peut pas les lire.</li>
          <li>Les CdM alimentent le bestiaire commun, consultable par tous les utilisateurs de SCIZ et depuis le bot Discord.</li>
          <li>SCIZ est hébergé par Hetzner Online GmbH, en Allemagne (Union européenne). Aucune autre donnée n'est transmise à des tiers.</li>
        </ul>

        <h3 id="conservation"><a href="#conservation" class="anchor" aria-label="Lien vers cette section" @click.prevent="go('conservation')">#</a>Conservation et suppression</h3>
        <ul>
          <li>Les mails reçus sont supprimés dans les 24 heures qui suivent leur traitement.</li>
          <li>Les autres données sont conservées tant que votre compte existe.</li>
          <li>La suppression du compte, depuis la page Profil, efface votre compte, votre courriel, votre mot de passe d'application, vos réglages et vos partages. Les informations de jeu déjà extraites, notamment les CdM du bestiaire commun, peuvent être conservées.</li>
        </ul>

        <h3 id="cookies"><a href="#cookies" class="anchor" aria-label="Lien vers cette section" @click.prevent="go('cookies')">#</a>Cookies et stockage local</h3>
        <ul>
          <li>Un seul cookie, <code>sciz_session</code>, qui vous garde connecté. Il expire à la fin de la durée de session choisie dans votre profil.</li>
          <li>L'extension SCIZ dans MountyHall garde dans votre navigateur un jeton valable 90 jours (lecture, et écriture des seuls échos), vos réglages et les dernières données affichées, pour les remontrer sans attendre (30 minutes, une heure pour la carte). Elle se connecte seule si vous êtes inscrit à SCIZ ; désactivez-la dans les options du jeu pour l'arrêter.</li>
          <li>Vos préférences d'affichage (thème, coterie, filtres) sont enregistrées dans votre navigateur.</li>
          <li>Aucun traceur ni mesure d'audience. Les polices sont hébergées par SCIZ. Les blasons sont chargés depuis leur site d'origine (MountyHall ou l'hébergeur choisi), qui voit alors votre adresse IP.</li>
        </ul>

        <h3 id="discord"><a href="#discord" class="anchor" aria-label="Lien vers cette section" @click.prevent="go('discord')">#</a>Bot Discord</h3>
        <ul>
          <li>Le bot ne traite que les commandes <code>/sciz</code> qui lui sont adressées. Il ne lit pas les messages des salons.</li>
          <li>Il conserve l'identifiant du salon associé à une coterie, jusqu'à <code>/sciz unregister</code>.</li>
          <li>Il ne conserve votre identifiant et votre nom Discord que si vous liez votre compte à votre trõll avec <code>/sciz link</code>, pour vous montrer vos échos et vous mentionner selon votre réglage. Vous pouvez le délier depuis la page Profil. Il ne conserve rien d'autre des utilisateurs Discord.</li>
          <li>Des journaux techniques (identifiant de salon, coterie, commande) servent uniquement au diagnostic.</li>
        </ul>

        <h3 id="droits"><a href="#droits" class="anchor" aria-label="Lien vers cette section" @click.prevent="go('droits')">#</a>Vos droits</h3>
        <p>Conformément au RGPD, vous pouvez accéder à vos données, les rectifier, les effacer ou vous opposer à leur traitement. Vous pouvez supprimer votre compte vous-même depuis la page Profil, ou nous écrire (voir <a href="#contact" @click.prevent="go('contact')">Contact</a>). Vous pouvez aussi adresser une réclamation à la <a href="https://www.cnil.fr/fr/plaintes" target="_blank" rel="noopener">CNIL</a>.</p>
      </section>

      <section>
        <h2 id="contact"><a href="#contact" class="anchor" aria-label="Lien vers cette section" @click.prevent="go('contact')">#</a>Contact</h2>
        <p>SCIZ est maintenu par sa communauté. Pour toute question ou demande : <a href="https://github.com/sciz-mh/sciz/issues" target="_blank" rel="noopener">ouvrez un ticket sur GitHub</a>, ou envoyez un message dans le jeu au <a href="https://games.mountyhall.com/mountyhall/View/PJView.php?ai_IDPJ=104126" target="_blank" rel="noopener">trõll créateur de SCIZ</a>.</p>
      </section>
    </main>
  </div>
</template>

<script setup>
import { image } from '../lib/images'
import { isAuthenticated } from '../lib/session'

const UPDATED = '14 décembre 2026'
const toc = [
  { id: 'conditions', title: "Conditions d'utilisation" },
  { id: 'confidentialite', title: 'Politique de confidentialité' },
  { id: 'donnees', title: 'Données collectées', sub: true },
  { id: 'utilisation', title: 'Utilisation et partage', sub: true },
  { id: 'conservation', title: 'Conservation et suppression', sub: true },
  { id: 'cookies', title: 'Cookies et stockage local', sub: true },
  { id: 'discord', title: 'Bot Discord', sub: true },
  { id: 'droits', title: 'Vos droits', sub: true },
  { id: 'contact', title: 'Contact' },
]

// Met l'ancre dans l'adresse (lien partageable) et fait défiler jusqu'à la section
function go (id) {
  history.replaceState(history.state, '', '#' + id)
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
</script>

<style scoped>
.legal { min-height: 100vh; }
.legal-header {
  max-width: 820px; margin: 0 auto; padding: 16px 24px;
  display: flex; align-items: center; justify-content: space-between;
}
.brand-logo { height: 24px; width: auto; }
.brand { display: inline-flex; align-items: center; gap: 10px; font-weight: 700; letter-spacing: 0.04em; text-decoration: none; color: inherit; }
.legal-main { max-width: 820px; margin: 0 auto; padding: 8px 24px 60vh; line-height: 1.65; }
.legal-title { font-size: clamp(1.6rem, 4vw, 2.2rem); font-weight: 750; line-height: 1.2; margin: 16px 0 4px; }
.toc { display: flex; flex-direction: column; gap: 4px; padding: 16px 20px; margin: 24px 0 8px; border-radius: 12px; }
.toc a { text-decoration: none; }
.toc a.sub { padding-left: 18px; font-size: 0.95em; }
section { margin-top: 36px; }
h2 { font-size: 1.45rem; font-weight: 700; margin-bottom: 10px; }
h3 { font-size: 1.1rem; font-weight: 650; margin: 24px 0 6px; }
h2, h3 { position: relative; scroll-margin-top: 16px; }
.anchor {
  position: absolute; left: -1.1em; width: 1em; text-decoration: none;
  opacity: 0; transition: opacity 0.15s; color: rgb(var(--v-theme-primary));
}
h2:hover .anchor, h3:hover .anchor, .anchor:focus-visible { opacity: 1; }
ul { padding-left: 1.3em; }
li { margin: 4px 0; }
code { font-size: 0.9em; padding: 1px 5px; border-radius: 4px; background: rgba(var(--v-theme-on-surface), 0.07); }
a { color: rgb(var(--v-theme-primary)); }
@media (max-width: 600px) {
  .anchor { display: none; }
}
</style>
