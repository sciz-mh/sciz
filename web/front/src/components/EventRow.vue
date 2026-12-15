<template>
  <article
    class="event-row"
    :class="{ expanded, compact }"
    :aria-expanded="expanded"
  >
    <div class="row-head">
    <div class="row-main" role="button" tabindex="0" :aria-label="item.summary" @click="$emit('toggle')" @keydown.enter.prevent="$emit('toggle')" @keydown.space.prevent="$emit('toggle')">
      <div class="ev-icon" :class="`text-${item.type.color}`">
        <img :src="item.icon" alt="">
      </div>
      <div class="row-content">
        <div class="row-summary" :class="{ clamp: !expanded }">{{ expanded ? item.summary : item.title }}</div>
        <div class="row-meta">
          <span class="meta-owner">
            <TrollAvatar :src="item.event.owner_blason_uri" :name="item.event.owner_nom" :seed="item.event.owner_id" :size="20" rounded="sm" fit="contain" />
            {{ item.event.owner_nom || item.event.owner_id }}
          </span>
          <span class="dot">|</span>
          <time :datetime="new Date(item.time).toISOString()" :title="formatDateTime(item.time)">{{ formatTime(item.time) }}</time>
          <span class="dot">|</span>
          <span :class="`text-${item.type.color}`" class="meta-type">{{ item.type.label }}</span>
        </div>
      </div>
    </div>
      <div class="row-actions">
        <template v-if="desktop">
          <v-btn icon variant="text" size="small" :aria-label="'Copier'" @click="copyText(item.repr, 'Notification copiée')">
            <v-icon :icon="mdiContentCopy" size="18" />
            <v-tooltip activator="parent">Copier la notification</v-tooltip>
          </v-btn>
          <v-btn icon variant="text" size="small" aria-label="Mail d'origine" @click="$emit('mail')">
            <v-icon :icon="mdiEmailOutline" size="18" />
            <v-tooltip activator="parent">Voir le mail d'origine</v-tooltip>
          </v-btn>
          <v-btn v-if="own" icon variant="text" size="small" aria-label="Supprimer" @click="$emit('delete')">
            <v-icon :icon="mdiTrashCanOutline" size="18" />
            <v-tooltip activator="parent">Supprimer</v-tooltip>
          </v-btn>
        </template>
        <v-menu v-else location="bottom end">
          <template #activator="{ props: p }">
            <v-btn v-bind="p" icon variant="text" size="small" aria-label="Actions"><v-icon :icon="mdiDotsVertical" /></v-btn>
          </template>
          <v-list density="comfortable">
            <v-list-item :prepend-icon="mdiContentCopy" title="Copier la notification" @click="copyText(item.repr, 'Notification copiée')" />
            <v-list-item :prepend-icon="mdiEmailOutline" title="Voir le mail d'origine" @click="$emit('mail')" />
            <v-list-item v-if="own" :prepend-icon="mdiTrashCanOutline" title="Supprimer" base-color="error" @click="$emit('delete')" />
          </v-list>
        </v-menu>
      </div>
    </div>
    <v-expand-transition>
      <div v-if="expanded" class="row-details">
        <EventDetails :item="item" />
      </div>
    </v-expand-transition>
  </article>
</template>

<script setup>
import { computed } from 'vue'
import { useDisplay } from 'vuetify'
import { mdiContentCopy, mdiEmailOutline, mdiTrashCanOutline, mdiDotsVertical } from '@mdi/js'
import TrollAvatar from './TrollAvatar.vue'
import EventDetails from './EventDetails.vue'
import { copyText } from '../lib/notify'
import { formatTime, formatDateTime } from '../lib/time'
import { session } from '../lib/session'

const props = defineProps({
  item: { type: Object, required: true },
  expanded: Boolean,
  compact: Boolean,
})
defineEmits(['toggle', 'mail', 'delete'])

const { mdAndUp } = useDisplay()
const desktop = computed(() => mdAndUp.value)
const own = computed(() => session.user && props.item.event.owner_id === session.user.id)
</script>

<style scoped>
.event-row {
  border-radius: 12px;
  transition: background-color 0.15s;
}
.event-row:hover, .event-row.expanded {
  background: rgba(var(--v-theme-on-surface), 0.04);
}
.row-head { display: flex; align-items: flex-start; }
.row-main {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 12px 10px 12px 12px;
  cursor: pointer;
  border-radius: 12px;
  outline: none;
}
.row-main:focus-visible { box-shadow: 0 0 0 2px rgb(var(--v-theme-primary)); }
.compact .row-main { padding-top: 7px; padding-bottom: 7px; align-items: center; }
.compact .row-actions { padding-top: 3px; }
.ev-icon {
  width: 38px; height: 38px;
  border-radius: 11px;
  display: grid; place-items: center;
  flex-shrink: 0;
  position: relative;
  overflow: hidden;
}
.ev-icon::before {
  content: '';
  position: absolute; inset: 0;
  background: currentColor;
  opacity: 0.16;
}
.ev-icon img { width: 24px; height: 24px; object-fit: contain; position: relative; }
.compact .ev-icon { width: 30px; height: 30px; border-radius: 9px; }
.compact .ev-icon img { width: 19px; height: 19px; }
.row-content { flex: 1 1 auto; min-width: 0; }
.row-summary { line-height: 1.45; word-break: break-word; }
.row-summary.clamp {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.compact .row-summary.clamp { -webkit-line-clamp: 1; line-clamp: 1; }
.row-meta {
  display: flex; align-items: center; flex-wrap: wrap; gap: 6px;
  margin-top: 4px;
  font-size: 0.82rem;
  opacity: 0.72;
}
.compact .row-meta { display: none; }
.meta-owner { display: inline-flex; align-items: center; gap: 6px; font-weight: 550; }
.meta-type { font-weight: 600; }
.dot { opacity: 0.5; }
time { font-variant-numeric: tabular-nums; }
.row-actions {
  display: flex; align-items: center;
  padding: 10px 6px 0 0;
  flex-shrink: 0;
  opacity: 0;
  transition: opacity 0.15s;
}
.event-row:hover .row-actions, .event-row.expanded .row-actions, .row-actions:focus-within { opacity: 1; }
@media (hover: none), (max-width: 959px) {
  .row-actions { opacity: 1; }
}
.row-details { padding: 0 12px 14px 64px; }
@media (max-width: 599px) {
  .row-main { gap: 10px; padding-left: 6px; padding-right: 0; }
  .row-details { padding: 0 6px 12px; }
}
</style>
