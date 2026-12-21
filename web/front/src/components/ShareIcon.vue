<template>
  <component :is="bouton ? 'button' : 'span'" :type="bouton ? 'button' : undefined" class="share-icon" :class="{ on, bouton }" :aria-label="label + (on ? ' : partagé' : ' : non partagé') + (bouton ? ', bouton' : '')" :role="bouton ? undefined : 'img'">
    <v-icon :icon="icon" size="15" />
    <v-tooltip activator="parent">{{ label }} : {{ on ? 'partagé' : 'non partagé' }}</v-tooltip>
  </component>
</template>

<script setup>
defineProps({ on: Boolean, icon: { type: String, required: true }, label: { type: String, required: true }, bouton: Boolean })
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
.share-icon.bouton { cursor: pointer; border: 0; background: none; color: inherit; opacity: 0.6; box-shadow: inset 0 0 0 1px currentColor; width: 28px; height: 24px; }
.share-icon.bouton:hover { opacity: 1; background: rgba(var(--v-theme-on-surface), 0.08); }
.share-icon.bouton:focus-visible { outline: 2px solid rgb(var(--v-theme-primary)); }
.share-icon.on, .share-icon.bouton.on { opacity: 1; color: rgb(var(--v-theme-success)); background: rgba(var(--v-theme-success), 0.12); }
</style>
