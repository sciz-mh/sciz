<template>
  <v-select
    :model-value="modelValue"
    :items="items"
    item-title="nom"
    item-value="id"
    :loading="groups.loading"
    hide-details
    density="comfortable"
    variant="outlined"
    class="coterie-select"
    :menu-props="{ maxHeight: 420 }"
    aria-label="Coterie affichée"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <template #selection="{ item }">
      <div class="d-flex align-center ga-2 min-w-0">
        <TrollAvatar :src="item.blason_uri" :name="item.nom" :seed="item.id" :size="24" rounded="md" />
        <span class="text-truncate font-weight-medium">{{ item.nom }}</span>
        <span class="coterie-num">{{ item.id ? 'n° ' + item.id : 'Admin' }}</span>
      </div>
    </template>
    <template #item="{ props: itemProps, item }">
      <v-list-subheader v-if="item.header" class="section-title">{{ item.header }}</v-list-subheader>
      <v-list-item v-bind="itemProps" :title="item.nom" :subtitle="item.desc || undefined">
        <template #prepend>
          <TrollAvatar :src="item.blason_uri" :name="item.nom" :seed="item.id" :size="32" rounded="md" class="mr-3" />
        </template>
        <template v-if="item.id" #append><span class="coterie-num ml-3">n° {{ item.id }}</span></template>
      </v-list-item>
    </template>
  </v-select>
</template>

<script setup>
import { computed } from 'vue'
import TrollAvatar from './TrollAvatar.vue'
import { TOUTES, groups } from '../lib/coteries'

defineProps({ modelValue: { type: Number, default: null } })
defineEmits(['update:modelValue'])

const items = computed(() => {
  const list = []
  if (groups.perso) list.push({ ...groups.perso, header: 'Personnelle' })
  groups.coteries.forEach((c, i) => list.push({ ...c, header: i === 0 ? 'Groupes' : null }))
  if (groups.admin) list.push({ ...TOUTES, header: 'Admin' })
  return list
})
</script>

<style scoped>
.coterie-select { min-width: 220px; max-width: 360px; }
.min-w-0 { min-width: 0; }
</style>
