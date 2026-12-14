<template>
  <label class="share-switch" :class="{ on: modelValue }">
    <v-icon :icon="icon" class="share-icon" />
    <div class="share-text">
      <div class="font-weight-medium">{{ title }}</div>
      <div class="text-body-small text-medium-emphasis">{{ text }}</div>
    </div>
    <v-switch :model-value="modelValue" hide-details density="compact" class="share-toggle" :aria-label="title" @update:model-value="$emit('update:modelValue', !!$event)" />
  </label>
</template>

<script setup>
defineProps({ modelValue: Boolean, icon: { type: String, required: true }, title: { type: String, required: true }, text: { type: String, default: '' } })
defineEmits(['update:modelValue'])
</script>

<style scoped>
.share-switch {
  display: flex; align-items: center; gap: 12px;
  padding: 10px 8px 10px 14px;
  border-radius: 12px;
  border: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  cursor: pointer;
  transition: background-color 0.15s, border-color 0.15s;
}
.share-switch.on { background: rgba(var(--v-theme-primary), 0.06); border-color: rgba(var(--v-theme-primary), 0.3); }
.share-icon { opacity: 0.7; }
.on .share-icon { color: rgb(var(--v-theme-primary)); opacity: 1; }
.share-text { flex: 1 1 0; min-width: 0; }
.share-toggle { flex: 0 0 auto; }
.share-icon { flex: 0 0 auto; }
</style>
