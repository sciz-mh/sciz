<template>
  <v-dialog :model-value="!!proie" max-width="560" scrollable @update:model-value="$emit('fermer')">
    <v-card class="card-outlined">
      <v-card-title class="pt-4 d-flex align-center">Écho de chasse<v-spacer /><v-btn icon variant="text" size="small" aria-label="Fermer" @click="$emit('fermer')"><v-icon :icon="mdiClose" /></v-btn></v-card-title>
      <v-card-text>
        <p class="mb-2">Proie : <b>{{ proie?.nom }}</b> ({{ proie?.id }})</p>
        <v-alert v-if="erreur" type="error" variant="tonal" density="compact" class="mb-2">{{ erreur }}</v-alert>
        <v-skeleton-loader v-if="!choix && !erreur" type="text@4" />
        <template v-else-if="choix">
          <v-select v-if="choix.echos?.length" v-model="echo" :items="lesquels" label="Ajouter à" density="compact" hide-details class="mb-2" />
          <v-checkbox v-model="tous" :disabled="!tous && trolls.length + groupes.length > 0" label="Toute la coterie" density="compact" hide-details />
          <Destinataires :disabled="tous" v-model:trolls="trolls" v-model:groupes="groupes" :membres="choix.membres" :tous-groupes="choix.groupes" />
        </template>
      </v-card-text>
      <v-card-actions>
        <v-spacer />
        <v-btn variant="text" @click="$emit('fermer')">Annuler</v-btn>
        <v-btn color="primary" variant="flat" :loading="envoi" :disabled="!pret" @click="lance">{{ echo ? 'Ajouter à cet écho' : 'Lancer l\'écho de chasse' }}</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup>
// Carte : désigner une proie à des trõlls de la coterie (admins). Mêmes règles que modules/proies.py
import { computed, ref, watch } from 'vue'
import { mdiClose } from '@mdi/js'
import Destinataires from './Destinataires.vue'
import { getProies, lanceProies } from '../lib/api'
import { notify } from '../lib/notify'
import { apercu } from '../lib/session'

const props = defineProps({ coterieId: { type: Number, required: true }, proie: { type: Object, default: null } }) // { id, nom }
const emit = defineEmits(['fermer'])

const choix = ref(null)   // { membres, groupes, echos }
const echo = ref('')      // celui à compléter ; sinon un nouveau
const tous = ref(false)
const trolls = ref([])
const groupes = ref([])
const envoi = ref(false)
const erreur = ref('')
const lesquels = computed(() => [{ title: 'Un nouvel écho de chasse', value: '' },
  ...choix.value.echos.map((e) => ({ title: `Écho de chasse du ${e.le} (${e.proies} proie${e.proies > 1 ? 's' : ''})`, value: e.cle }))])
watch(echo, (cle) => {
  const e = choix.value?.echos.find((x) => x.cle === cle)
  tous.value = !!e && choix.value.membres.every((m) => e.trolls.includes(m.id))
  const siens = e ? choix.value.groupes.filter((g) => e.groupes?.includes(g.id)) : []
  if (siens.length) tous.value = false
  groupes.value = siens.map((g) => g.id)
  trolls.value = e && !tous.value ? e.trolls.filter((t) => !siens.some((g) => g.trolls.includes(t))) : []
})
const pret = computed(() => !!choix.value && (tous.value || trolls.value.length + groupes.value.length > 0))
watch(() => props.coterieId, () => { choix.value = null; echo.value = ''; tous.value = false; trolls.value = []; groupes.value = [] })
watch(() => props.proie, async (p) => {
  if (!p) return
  erreur.value = echo.value = ''
  const c = props.coterieId
  try { const d = await getProies(c); if (c === props.coterieId) choix.value = d } catch (e) { erreur.value = e.message }
})

async function lance () {
  const c = props.coterieId
  envoi.value = true
  erreur.value = ''
  try {
    const pour = tous.value ? ['tous'] : [...groupes.value.map((g) => 'groupe:' + g), ...trolls.value.map((t) => 'troll:' + t)]
    const d = await lanceProies(c, { mobs: [props.proie], pour, echo: echo.value || undefined })
    if (apercu) window.parent.postMessage({ sciz_proies: { coterie: c, paires: d.proies } }, '*') // l'extension met la vue à jour
    notify.success(echo.value ? 'Proie ajoutée' : 'Écho de chasse lancé')
    emit('fermer')
  } catch (e) { erreur.value = e.message } finally { envoi.value = false }
}
</script>
