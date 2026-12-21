<template>
  <div class="cercle">
    <svg ref="svg" :width="taille" :height="taille" :viewBox="`0 0 ${taille} ${taille}`" @pointerdown="saisit">
      <g
        v-for="(a, i) in anneaux" :key="i" :class="['anneau', 'a' + i]" role="slider" tabindex="0"
        :aria-label="a.label" :aria-valuemin="0" :aria-valuemax="a.max" :aria-valuenow="limites[i]" :aria-valuetext="`${limites[i]} par jour`"
        @keydown="clavier(i, $event)"
      >
        <circle :cx="c" :cy="c" :r="ray(i)" class="piste" :stroke-width="ep" />
        <!-- Ce que MountyHall permet au-delà du réglage : réservé (admins) -->
        <path :d="arc(i, a.max, a.total)" class="reserve" :stroke-width="ep" />
        <path v-if="limites[i]" :d="arc(i, 0, limites[i])" class="limite" :stroke-width="ep" />
        <path v-if="a.usage" :d="arc(i, 0, Math.min(a.usage, a.total))" :class="['usage', couleur(i)]" :stroke-width="ep * 0.5" />
        <circle :cx="pt(i, limites[i])[0]" :cy="pt(i, limites[i])[1]" :r="ep * 0.75" class="poignee" />
      </g>
    </svg>
    <div class="centre"><slot /></div>
  </div>
</template>

<script setup>
// Cercle des appels MountyHall, un anneau par sorte d'appels (de l'extérieur vers l'intérieur).
// Chaque anneau montre les appels des dernières 24 h ; sa poignée règle la limite (glisser, clic ou flèches).
// La fin d'un anneau, au-delà de max, est la part que seuls les admins des coteries peuvent utiliser.
import { computed, ref } from 'vue'

const props = defineProps({
  anneaux: { type: Array, required: true }, // [{ usage, total (limite MountyHall), max (le plus réglable), label }]
  taille: { type: Number, default: 190 },
})
const limites = defineModel({ type: Array, required: true })
const svg = ref(null)
const ep = 12
const ecart = 8
const c = computed(() => props.taille / 2)
const ray = (i) => props.taille / 2 - ep - i * (ep + ecart)
const angle = (i, v) => (v / props.anneaux[i].total) * 2 * Math.PI - Math.PI / 2
const pt = (i, v) => [c.value + ray(i) * Math.cos(angle(i, v)), c.value + ray(i) * Math.sin(angle(i, v))]
function arc (i, a, b) {
  const t = props.anneaux[i].total
  if (b - a >= t) b = a + t - 0.001
  const [x0, y0] = pt(i, a); const [x1, y1] = pt(i, b)
  return `M ${x0} ${y0} A ${ray(i)} ${ray(i)} 0 ${b - a > t / 2 ? 1 : 0} 1 ${x1} ${y1}`
}
function couleur (i) {
  const { usage, max } = props.anneaux[i]
  return usage <= limites.value[i] ? 'ok' : usage <= max ? 'attention' : 'danger'
}
function regle (i, v) { limites.value = limites.value.map((x, j) => (j === i ? v : x)) }

function vers (i, e) {
  const b = svg.value.getBoundingClientRect()
  let a = Math.atan2(e.clientY - b.top - b.height / 2, e.clientX - b.left - b.width / 2) + Math.PI / 2
  if (a < 0) a += 2 * Math.PI
  const { total, max } = props.anneaux[i]
  const v = Math.round((a / (2 * Math.PI)) * total)
  // Au-delà de max, la poignée reste à max, ou retombe à 0 si l'on est plus près du haut
  regle(i, v > max ? (v > (max + total) / 2 ? 0 : max) : v)
}
function saisit (e) {
  const b = svg.value.getBoundingClientRect()
  const d = Math.hypot(e.clientX - b.left - b.width / 2, e.clientY - b.top - b.height / 2) * (props.taille / b.width)
  // L'anneau le plus proche du point cliqué ; au centre, rien
  const i = props.anneaux.reduce((m, _, j) => (Math.abs(ray(j) - d) < Math.abs(ray(m) - d) ? j : m), 0)
  if (Math.abs(ray(i) - d) > ep + ecart / 2) return
  e.preventDefault()
  svg.value.setPointerCapture(e.pointerId)
  vers(i, e)
  const bouge = (m) => vers(i, m)
  svg.value.addEventListener('pointermove', bouge)
  svg.value.addEventListener('lostpointercapture', () => svg.value?.removeEventListener('pointermove', bouge), { once: true })
}
function clavier (i, e) {
  const d = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[e.key]
  if (d === undefined) return
  e.preventDefault()
  regle(i, Math.max(0, Math.min(props.anneaux[i].max, limites.value[i] + d)))
}
</script>

<style scoped>
.cercle { position: relative; display: inline-grid; place-items: center; }
svg { cursor: pointer; touch-action: none; }
.anneau { outline: none; }
.anneau:focus-visible .piste { stroke: rgba(var(--v-theme-primary), 0.35); }
.centre { position: absolute; text-align: center; pointer-events: none; }
circle, path { fill: none; stroke-linecap: round; }
.piste { stroke: rgb(var(--v-theme-surface-light)); }
.reserve { stroke: rgba(var(--v-theme-on-surface), 0.12); stroke-dasharray: 3 4; stroke-linecap: butt; }
.a0 .limite { stroke: rgba(var(--v-theme-primary), 0.3); }
.a1 .limite { stroke: rgba(var(--v-theme-info), 0.3); }
.usage.ok { stroke: rgb(var(--v-theme-success)); }
.usage.attention { stroke: rgb(var(--v-theme-warning)); }
.usage.danger { stroke: rgb(var(--v-theme-error)); }
.poignee { stroke: rgb(var(--v-theme-surface)); stroke-width: 3; }
.a0 .poignee { fill: rgb(var(--v-theme-primary)); }
.a1 .poignee { fill: rgb(var(--v-theme-info)); }
</style>
