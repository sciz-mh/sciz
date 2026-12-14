<template>
  <span class="share-icon" :class="{ on }" :aria-label="label + (on ? ' : partagé' : ' : non partagé')" role="img">
    <v-icon :icon="icon" size="15" />
    <v-tooltip activator="parent">{{ label }} : {{ on ? 'partagé' : 'non partagé' }}</v-tooltip>
  </span>
</template>

<script setup>
defineProps({ on: Boolean, icon: { type: String, required: true }, label: { type: String, required: true } })
</script>

<style scoped>
.share-icon {
  display: inline-grid; place-items: center;
  width: 24px; height: 22px;
  border-radius: 6px;
  opacity: 0.35;
  position: relative;
}
.share-icon:not(.on)::after {
  content: '';
  position: absolute;
  width: 18px; height: 1.5px;
  background: currentColor;
  transform: rotate(-35deg);
}
.share-icon.on { opacity: 1; color: rgb(var(--v-theme-success)); background: rgba(var(--v-theme-success), 0.12); }
</style>
