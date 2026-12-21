<template>
  <div :title="bulle" class="date-mh">
    <div v-if="jour" class="jour-mh">{{ jour }}</div>
    <div ref="el" class="ligne">{{ court ? texte.court : texte.long }}</div>
  </div>
</template>

<script setup>
// Date trõll en entier, ou en version courte si elle ne tient pas sur la ligne
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

defineProps({ texte: { type: Object, required: true }, jour: { type: String, default: null }, bulle: { type: String, default: '' } })
const el = ref(null)
const court = ref(false)

function ajuste () {
  court.value = false
  nextTick(() => { court.value = !!el.value && el.value.scrollWidth > el.value.clientWidth })
}
onMounted(() => { ajuste(); window.addEventListener('resize', ajuste) })
onBeforeUnmount(() => window.removeEventListener('resize', ajuste))
</script>

<style scoped>
.date-mh { font-size: 0.72rem; line-height: 1.2; min-width: 0; }
.ligne { opacity: 0.7; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.jour-mh { font-weight: 700; color: rgb(var(--v-theme-primary)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
</style>
