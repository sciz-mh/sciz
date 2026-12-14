<template>
  <v-dialog :model-value="modelValue" max-width="460" @update:model-value="$emit('update:modelValue', $event)">
    <v-card class="card-outlined">
      <v-card-title class="pt-4 text-wrap">{{ title }}</v-card-title>
      <v-card-text>{{ text }}</v-card-text>
      <v-card-actions>
        <v-spacer />
        <v-btn @click="$emit('update:modelValue', false)">Annuler</v-btn>
        <v-btn :color="color" variant="flat" :loading="loading" @click="$emit('confirm')">{{ confirm }}</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup>
defineProps({
  modelValue: Boolean,
  title: { type: String, required: true },
  text: { type: String, default: '' },
  confirm: { type: String, default: 'Confirmer' },
  color: { type: String, default: 'error' },
  loading: Boolean,
})
defineEmits(['update:modelValue', 'confirm'])
</script>
