<template>
  <div class="rangs">
    <div v-for="s in tries" :key="s.cle" class="ligne" :class="{ absent: !profil[s.cle] }" :title="s.quoi">
      <img :src="image(s.icone)" alt="" width="28" height="28">
      <div class="milieu">
        <div class="d-flex ga-2"><span class="font-weight-medium">{{ s.nom }}</span><v-spacer /><span v-if="profil[s.cle]">{{ fmt(profil[s.cle][0]) }} {{ s.unite }}</span></div>
        <v-progress-linear :model-value="force(profil[s.cle])" color="primary" height="7" rounded class="my-1" :aria-label="s.nom" />
        <div class="text-body-small text-medium-emphasis">{{ profil[s.cle] ? `${rang(profil[s.cle][1])} sur ${fmt(profil[s.cle][2])}` : 'Pas pratiqué sur cette période' }}</div>
      </div>
    </div>
  </div>
</template>

<script setup>
// Les styles d'un trõll, du plus marqué au moins marqué, avec sa place parmi ceux qui les pratiquent
import { computed } from 'vue'
import { image } from '../lib/images'
import { fmt, rang } from '../lib/stats'
import { force, principaux, STYLES } from '../lib/styles'

const props = defineProps({ profil: { type: Object, required: true } })
const tries = computed(() => { const p = principaux(props.profil); return [...p, ...STYLES.filter((s) => !p.includes(s))] })
</script>

<style scoped>
.rangs { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 230px), 1fr)); gap: 12px 26px; }
.ligne { display: flex; align-items: center; gap: 12px; font-size: 0.9rem; }
.ligne.absent { opacity: 0.5; }
.ligne img { object-fit: contain; flex: none; }
.milieu { flex: 1; min-width: 0; }
</style>
