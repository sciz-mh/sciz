<template>
  <svg viewBox="-160 -150 320 300" class="radar" role="img" :aria-label="resume">
    <polygon v-for="r in [0.25, 0.5, 0.75, 1]" :key="r" :points="contour(() => r)" class="toile" />
    <line v-for="(s, i) in STYLES" :key="s.cle" x1="0" y1="0" :x2="xy(i, 1)[0]" :y2="xy(i, 1)[1]" class="toile" />
    <polygon :points="contour((s) => force(profil[s.cle]) / 100)" class="forme" />
    <g v-for="(s, i) in STYLES" :key="s.cle">
      <circle v-if="profil[s.cle]" :cx="xy(i, force(profil[s.cle]) / 100)[0]" :cy="xy(i, force(profil[s.cle]) / 100)[1]" r="4" class="point" />
      <image :href="image(s.icone)" :x="xy(i, 1.18)[0] - 11" :y="xy(i, 1.18)[1] - 17" width="22" height="22" :opacity="profil[s.cle] ? 1 : 0.35" />
      <text :x="xy(i, 1.18)[0]" :y="xy(i, 1.18)[1] + 15" class="nom" :class="{ absent: !profil[s.cle] }">{{ s.nom }}</text>
      <title>{{ s.nom }} : {{ lecture(s) }}</title>
      <circle :cx="xy(i, 1.18)[0]" :cy="xy(i, 1.18)[1]" r="20" fill="transparent" />
    </g>
  </svg>
</template>

<script setup>
// Profil d'un trõll sur tous les styles : plus on s'éloigne du centre, mieux il est placé parmi ceux qui pratiquent le style
import { computed } from 'vue'
import { image } from '../lib/images'
import { fmt, rang } from '../lib/stats'
import { force, principaux, STYLES } from '../lib/styles'

const props = defineProps({ profil: { type: Object, required: true } })
const R = 108
const xy = (i, r) => { const a = (2 * Math.PI * i) / STYLES.length - Math.PI / 2; return [R * r * Math.cos(a), R * r * Math.sin(a)] }
const contour = (f) => STYLES.map((s, i) => xy(i, f(s)).map((v) => v.toFixed(1)).join()).join(' ')
const lecture = (s) => { const v = props.profil[s.cle]; return v ? `${fmt(v[0])} ${s.unite}, ${rang(v[1])} sur ${fmt(v[2])}` : 'pas pratiqué' }
const resume = computed(() => 'Styles de jeu. ' + (principaux(props.profil).map((s) => `${s.nom} : ${lecture(s)}`).join(' ; ') || 'Aucune activité'))
</script>

<style scoped>
.radar { display: block; width: 100%; max-width: 430px; margin: 0 auto; }
.toile { fill: none; stroke: rgba(var(--v-theme-on-surface), 0.14); stroke-width: 1; }
.forme { fill: rgba(var(--v-theme-primary), 0.22); stroke: rgb(var(--v-theme-primary)); stroke-width: 2; stroke-linejoin: round; }
.point { fill: rgb(var(--v-theme-primary)); stroke: rgb(var(--v-theme-surface)); stroke-width: 2; }
.nom { font-size: 10.5px; font-weight: 600; text-anchor: middle; fill: rgb(var(--v-theme-on-surface)); }
.nom.absent { opacity: 0.5; font-weight: 400; }
</style>
