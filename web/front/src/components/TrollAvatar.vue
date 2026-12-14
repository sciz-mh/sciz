<template>
  <v-avatar :size="size" :rounded="rounded" class="troll-avatar" :style="loaded ? null : fallbackStyle">
    <span v-if="!loaded" class="initials" :style="{ fontSize: Math.round(size * 0.4) + 'px' }">{{ initials }}</span>
    <img v-if="src && !failed" v-show="loaded" :src="src" :alt="name || ''" class="avatar-img" :style="{ objectFit: fit }" referrerpolicy="no-referrer" @load="loaded = true" @error="failed = true">
  </v-avatar>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  src: { type: String, default: null },
  name: { type: String, default: '' },
  seed: { type: [String, Number], default: '' },
  size: { type: Number, default: 36 },
  rounded: { type: [String, Boolean], default: 'lg' },
  // cover : remplit (peut rogner) ; contain : blason entier
  fit: { type: String, default: 'cover' },
})

const failed = ref(false)
const loaded = ref(false)
watch(() => props.src, () => { failed.value = false; loaded.value = false })

const initials = computed(() => {
  const words = (props.name || '?').replace(/[^\p{L}\p{N} ]/gu, ' ').trim().split(/\s+/).filter(Boolean)
  if (!words.length) return '?'
  return (words.length === 1 ? words[0].slice(0, 2) : words[0][0] + words[words.length - 1][0]).toUpperCase()
})

const fallbackStyle = computed(() => {
  const s = String(props.seed || props.name)
  let h = 2166136261
  for (const c of s) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619) >>> 0 }
  const hue = Math.round((h % 1000) * 137.508) % 360
  return { background: `hsl(${hue} 38% 44%)`, color: '#fff' }
})
</script>

<style scoped>
.troll-avatar { flex-shrink: 0; }
.avatar-img { width: 100%; height: 100%; }
.initials { font-weight: 650; letter-spacing: 0.02em; }
</style>
