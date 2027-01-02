<template>
  <v-dialog :model-value="modelValue" max-width="720" scrollable @update:model-value="$emit('update:modelValue', $event)">
    <v-card class="card-outlined">
      <v-card-title class="pt-4 text-wrap">Comprendre les notifications Discord</v-card-title>
      <v-card-text class="text-body-medium">
        <h3>La couleur du bandeau indique le type d'événement</h3>
        <dl>
          <template v-for="[teinte, nom, sens, exemples] in COULEURS" :key="nom">
            <dt><span class="teinte" :style="{ background: teinte }" />{{ nom }}</dt>
            <dd><strong>{{ sens }}</strong><div class="text-medium-emphasis">{{ exemples }}</div></dd>
          </template>
        </dl>
        <h3>L'icône en tête indique le sens de l'action</h3>
        <p class="sens"><img :src="image('fight-icon')" alt=""><span><strong>Épées</strong> : un membre de la coterie agit contre quelqu'un.</span></p>
        <p class="sens"><img :src="image('shield')" alt=""><span><strong>Bouclier</strong> : un membre de la coterie ou son suivant est visé.</span></p>
        <p>Elle accompagne les notifications rouges et orange, et les noires quand la mort vient d'un combat.</p>
        <h3>Bon à savoir</h3>
        <ul>
          <li>Une attaque esquivée, parée ou résistée garde sa couleur. Seule une action ratée passe en gris.</li>
          <li>Une potion ou un parchemin est rouge s'il fait perdre des PV. Sinon, il est vert si les bonus dominent, orange dans les autres cas.</li>
          <li>Si plusieurs couleurs sont possibles, la première de la liste l'emporte.</li>
        </ul>
      </v-card-text>
      <v-card-actions>
        <v-spacer />
        <v-btn @click="$emit('update:modelValue', false)">Fermer</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup>
import { image } from '../lib/images'

defineProps({ modelValue: Boolean })
defineEmits(['update:modelValue'])

// Mêmes teintes et mêmes règles que modules/couleurs.py
const COULEURS = [
  ['#010101', 'Noir', 'Mort d\'un trõll ou d\'un monstre', 'Action mortelle, activation mortelle, perte de trésors à la mort'],
  ['#e02020', 'Rouge', 'Alerte, attaque, perte de PV ou piège', 'Alertes de SCIZ, AN, AP, BS, CdB, CA, PM, RP, GdS, Explo, hypnotisme, fracassage, balayage, projection, saisie, venin, pose ou déclenchement d\'un piège, mélange explosé'],
  ['#ff8c00', 'Orange', 'Malus sans perte de PV', 'FA, VT, FP, HE, glue, insultes, baroufle, pouvoirs de monstre'],
  ['#2ecc71', 'Vert', 'Bonus, soin ou protection', 'AdA, AdD, AdE, AE, AM, RA, VA, VL, VlC, BàM, BùM, sacrifice, camouflage, invisibilité, lévitation, shamaner, clonage, parade, retraite, interposition et CA programmées'],
  ['#9b59b6', 'Violet', 'Déplacement', 'DE, portails, téléportation, pistage'],
  ['#ff7eb9', 'Rose', 'Suivants, hors combat', 'Marquage, dressage, arrivée et ébrouement d\'un gowap, golemologie'],
  ['#3498db', 'Bleu', 'Information sur un monstre ou un trõll', 'CdM, AA'],
  ['#ffe100', 'Jaune', 'Trésors et champignons', 'IdT, télékinésie, IdC, cueillette'],
  ['#8b5a2b', 'Marron', 'Artisanat', 'Reniflement, minage, taille, réparation, mélange, concassage, grattage, bidouille, champignon planté, écriture magique, apprentissage d\'une sonorité ou d\'un maquillage'],
  ['#95a5a6', 'Gris', 'Vie du trõll et actions ratées', 'DLA, CONC, entraînement, apprentissage d\'un sortilège, calendrier, lancer de trésor'],
]
</script>

<style scoped>
h3 { font-size: 1rem; margin: 16px 0 8px; }
h3:first-child { margin-top: 0; }
dl { display: grid; grid-template-columns: max-content 1fr; gap: 10px 16px; }
dt { display: flex; align-items: center; gap: 8px; height: 1.5em; font-weight: 600; }
dd { margin: 0; }
.teinte { width: 14px; height: 14px; border-radius: 50%; border: 1px solid rgba(var(--v-theme-on-surface), 0.35); }
.sens { display: flex; align-items: center; gap: 10px; margin-bottom: 6px; }
.sens img { width: 24px; height: 24px; }
ul { padding-left: 20px; }
li { margin-bottom: 4px; }
</style>
