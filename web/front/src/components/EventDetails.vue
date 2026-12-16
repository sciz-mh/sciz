<template>
  <div class="details">
    <div v-if="d" class="d-flex align-center ga-3 mb-3">
      <TrollAvatar v-if="d.avatar" :src="d.avatar" :name="d.title" :seed="d.title" :size="40" />
      <div class="min-w-0">
        <div class="font-weight-bold details-title">
          <a v-if="d.link" :href="d.link" target="_blank" rel="noopener">{{ d.title }}</a>
          <span v-else>{{ d.title }}</span>
        </div>
        <div v-if="d.subtitle" class="text-body-medium text-medium-emphasis">{{ d.subtitle }}</div>
      </div>
      <v-spacer />
      <div v-if="d.gains.length" class="d-flex ga-1 flex-wrap justify-end">
        <v-chip v-for="g in d.gains" :key="g.label" size="small" variant="tonal" :color="g.cout ? 'warning' : 'success'">{{ g.label }} {{ g.value }}</v-chip>
      </div>
    </div>

    <div v-if="d && d.stats.length" class="stats mb-3">
      <div v-for="s in d.stats" :key="s.label" class="stat">
        <div class="stat-label">{{ s.label }}</div>
        <div class="stat-value">{{ s.value }}</div>
      </div>
    </div>

    <dl v-if="d && d.facts.length" class="facts mb-3">
      <template v-for="f in d.facts" :key="f.label">
        <dt>{{ f.label }}</dt>
        <dd>
          <CapaciteSpeciale v-if="f.value && typeof f.value === 'object'" :capacite="f.value" />
          <template v-else>{{ f.value }}</template>
        </dd>
      </template>
    </dl>

    <div class="raw">
      <div class="d-flex align-center mb-1">
        <span class="section-title">Notification</span>
        <v-spacer />
        <v-btn size="small" variant="text" :prepend-icon="mdiContentCopy" @click="copyText(item.repr, 'Notification copiée')">Copier</v-btn>
      </div>
      <div class="raw-text mono pre-wrap">{{ item.repr }}</div>
    </div>
  </div>
</template>

<script setup>
import CapaciteSpeciale from './CapaciteSpeciale.vue'
import { computed } from 'vue'
import { mdiContentCopy } from '@mdi/js'
import TrollAvatar from './TrollAvatar.vue'
import { eventDetails } from '../lib/events'
import { copyText } from '../lib/notify'

const props = defineProps({ item: { type: Object, required: true } })
const d = computed(() => eventDetails(props.item))
</script>

<style scoped>
.details {
  background: rgb(var(--v-theme-surface-light));
  border-radius: 12px;
  padding: 14px 16px;
}
.details-title { font-size: 1.02rem; }
.min-w-0 { min-width: 0; }
.stats {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(112px, 1fr));
  gap: 8px;
}
.stat {
  background: rgb(var(--v-theme-surface));
  border: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 10px;
  padding: 8px 10px;
}
.stat-label { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.05em; opacity: 0.6; }
.stat-value { font-weight: 650; font-variant-numeric: tabular-nums; }
.facts {
  display: grid;
  grid-template-columns: minmax(120px, max-content) 1fr;
  gap: 4px 16px;
  font-size: 0.92rem;
}
.facts dt { opacity: 0.6; }
.facts dd { margin: 0; }
.raw-text {
  background: rgb(var(--v-theme-surface));
  border: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 10px;
  padding: 10px 12px;
  max-height: 320px;
  overflow: auto;
}
@media (max-width: 599px) {
  .facts { grid-template-columns: 1fr; gap: 0; }
  .facts dd { margin-bottom: 6px; }
}
</style>
