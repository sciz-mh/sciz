<template>
  <v-text-field
    v-model="saisie" :prepend-inner-icon="mdiPound" placeholder="Numéro" inputmode="numeric" maxlength="12"
    hide-details clearable density="compact" title="Trõll, monstre, suivant, trésor, champignon, lieu, piège ou portail"
    aria-label="Rechercher un numéro : trõll, monstre, suivant, trésor, champignon, lieu, piège ou portail"
  />
</template>

<script setup>
// Recherche faite par le serveur dans tout l'historique : émise après une courte pause de frappe
import { onBeforeUnmount, ref, watch } from 'vue'
import { mdiPound } from '@mdi/js'

const model = defineModel({ type: String, default: '' })
const saisie = ref(model.value)
const chiffres = () => (saisie.value || '').replace(/\D/g, '')
let timer = null
watch(saisie, () => {
  clearTimeout(timer)
  timer = setTimeout(() => { model.value = chiffres() }, 500)
})
watch(model, (v) => { if (v !== chiffres()) saisie.value = v })   // effacé par la page
onBeforeUnmount(() => clearTimeout(timer))
</script>
