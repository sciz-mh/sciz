<template>
  <div ref="boite" class="carte">
    <canvas
      ref="toile" tabindex="0" role="application"
      :aria-label="`Carte du Hall, centrée sur ${Math.round(vue.x)} / ${Math.round(vue.y)}. Flèches pour se déplacer, plus et moins pour zoomer.`"
      @pointerdown="appuie" @pointermove="bouge" @pointerup="relache" @pointercancel="annule" @pointerleave="survol = null"
      @wheel.prevent="roule" @keydown="clavier"
    />
    <div v-if="survol" class="bulle" :style="{ left: survol.px + 'px', top: survol.py + 'px' }">
      <b>{{ survol.titre }}</b><template v-if="survol.texte"> : {{ survol.texte }}</template>
    </div>
    <div class="zoom">
      <v-btn icon size="small" elevation="2" aria-label="Zoomer" @click="zoome(1.5)"><v-icon :icon="mdiPlus" /></v-btn>
      <v-btn icon size="small" elevation="2" aria-label="Dézoomer" @click="zoome(1 / 1.5)"><v-icon :icon="mdiMinus" /></v-btn>
    </div>
  </div>
</template>

<script setup>
// Dessin de la carte. La vue : { x, y } au centre, { z } cases visibles dans la plus petite dimension.
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useTheme } from 'vuetify'
import { mdiMinus, mdiPlus } from '@mdi/js'
import { CAT, CATEGORIES, STATUTS, VUE_MAX, amas, cle, coinZone, dansZone, nomCase, resume } from '../lib/carte'
import { image } from '../lib/images'

const vue = defineModel('vue', { type: Object, required: true })
const props = defineProps({
  cases: { type: Map, required: true },
  trous: { type: Map, required: true },
  moi: { type: Object, default: null },
  trajet: { type: Object, default: null }, // { etapes } de lib/trajet.js
  marques: { type: Map, required: true }, // clé de case -> statut de diplomatie
  choix: { type: Object, default: null }, // case { x, y } ou zone { x, y, b } sélectionnée
})
const emit = defineEmits(['choisir'])

const REGLE = 22
const TRAJET = '#1565d8'
const Z_MIN = 8
const LIMITE = 115
const boite = ref(null)
const toile = ref(null)
const survol = shallowRef(null)
const taille = ref({ w: 0, h: 0 })
const theme = useTheme()
const couleurs = computed(() => theme.current.value.colors)
const borne = (v, a, b) => Math.min(b, Math.max(a, v))
// Pixels par case : z × z cases autour du centre, entières, sans ce que les règles recouvrent
const pas = (z = vue.value.z) => Math.max(1, Math.min(taille.value.w - 2 * (REGLE + 10), taille.value.h - 2 * REGLE)) / z

// Côté des zones : une case tant qu'elle reste lisible, sinon de quoi garder des icônes d'environ 26 pixels
const bloc = computed(() => { const t = pas(); return t >= 20 ? 1 : [3, 5, 10, 20, 30].find((b) => b * t >= 52) || 40 })
const zones = computed(() => amas(props.cases, bloc.value))

const icones = {}
for (const c of CATEGORIES) {
  if (!c.icon) continue
  const i = new Image()
  i.onload = dessine
  i.src = image(c.icon)
  icones[c.key] = i
}
icones.membres = icones.trolls

function change (v) {
  const n = { ...vue.value, ...v }
  const z = borne(n.z, Z_MIN, VUE_MAX)
  const l = LIMITE * Math.min(1, (VUE_MAX - z) / 100) // au-delà de 100 cases, la vue se recentre peu à peu sur le Hall entier
  vue.value = { x: borne(n.x, -l, l), y: borne(n.y, -l, l), z }
}
const ici = (px, py) => ({ x: vue.value.x + (px - taille.value.w / 2) / pas(), y: vue.value.y - (py - taille.value.h / 2) / pas() })

// Le point sous le curseur (ou le centre) ne bouge pas
function zoome (facteur, px = taille.value.w / 2, py = taille.value.h / 2) {
  const avant = ici(px, py)
  const z = borne(vue.value.z / facteur, Z_MIN, VUE_MAX)
  const p = pas(z)
  change({ z, x: avant.x - (px - taille.value.w / 2) / p, y: avant.y + (py - taille.value.h / 2) / p })
}

// --- Souris, doigts, clavier ---
const doigts = new Map()
let depart = null
const pos = (e) => { const r = toile.value.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top] }
function appuie (e) {
  if (e.button > 0) return
  toile.value.setPointerCapture(e.pointerId)
  doigts.set(e.pointerId, pos(e))
  depart = doigts.size === 1 ? { p: pos(e), glisse: false } : { glisse: true }
}
function bouge (e) {
  const p = pos(e)
  const avant = doigts.get(e.pointerId)
  if (!avant) return e.pointerType === 'mouse' ? survole(p) : undefined
  if (doigts.size === 2) {
    const [autre] = [...doigts].filter(([i]) => i !== e.pointerId).map(([, q]) => q)
    const ecart = (q) => Math.hypot(q[0] - autre[0], q[1] - autre[1])
    if (ecart(avant) > 5) zoome(ecart(p) / ecart(avant), (p[0] + autre[0]) / 2, (p[1] + autre[1]) / 2)
  } else if (depart && !depart.glisse && Math.hypot(p[0] - depart.p[0], p[1] - depart.p[1]) < 6) {
    return // pas encore un glissement : peut-être un clic
  } else {
    if (depart) depart.glisse = true
    survol.value = null
    change({ x: vue.value.x - (p[0] - avant[0]) / pas(), y: vue.value.y + (p[1] - avant[1]) / pas() })
  }
  doigts.set(e.pointerId, p)
}
function relache (e) {
  const clic = doigts.has(e.pointerId) && depart && !depart.glisse
  annule(e)
  if (!clic) return
  emit('choisir', cible(ici(...pos(e))))
}
function annule (e) {
  doigts.delete(e.pointerId)
  if (!doigts.size) depart = null
}
// Ce que désigne un point : la zone si elle contient plusieurs cases occupées, la case occupée s'il n'y en a qu'une, sinon la case exacte
function cible (p) {
  const c = { x: Math.round(p.x), y: Math.round(p.y) }
  const b = bloc.value
  if (b === 1) return c
  const z = { ...coinZone(c.x, c.y, b), b }
  const a = zones.value.get(cle(z.x, z.y))
  if (!a) return c
  return a.n === 1 ? { x: a.mx, y: a.my } : z
}
function survole (p) {
  const c = cible(ici(...p))
  const els = (c.b ? zones.value : props.cases).get(cle(c.x, c.y))?.els || []
  const trous = c.b ? 0 : props.trous.get(cle(c.x, c.y))
  const nb = c.b ? [...props.trous.keys()].filter((k) => { const x = Math.round(k / 10000); return dansZone(c, x, k - x * 10000) }).length : 0
  survol.value = { titre: nomCase(c), px: borne(p[0] + 14, 0, Math.max(0, taille.value.w - 230)), py: p[1] + 18 > taille.value.h - 60 ? p[1] - 46 : p[1] + 18,
    texte: [resume(els), trous && `trou de météorite (jusqu'à N ${trous})`, nb && `${nb} trou${nb > 1 ? 's' : ''} de météorite`].filter(Boolean).join(', ') }
}
const roule = (e) => zoome(Math.exp(-borne(e.deltaY * (e.deltaMode ? 30 : 1), -300, 300) / 400), ...pos(e))
function clavier (e) {
  const d = vue.value.z / 10
  const f = { ArrowLeft: () => change({ x: vue.value.x - d }), ArrowRight: () => change({ x: vue.value.x + d }), ArrowUp: () => change({ y: vue.value.y + d }), ArrowDown: () => change({ y: vue.value.y - d }),
    '+': () => zoome(1.3), '-': () => zoome(1 / 1.3), Enter: () => emit('choisir', cible(vue.value)) }[e.key]
  if (f) { e.preventDefault(); f() }
}

// --- Dessin ---
let prevu = 0
function dessine () { prevu ||= requestAnimationFrame(() => { prevu = 0; peint() }) }
watch([() => props.cases, () => props.trous, () => props.choix, () => props.moi, () => props.marques, () => props.trajet, vue, taille, couleurs], dessine)

const opacite = (vu) => (vu < 1440 ? 1 : vu < 10080 ? 0.6 : 0.4)

// Trou, puits, geyser : traits rouges montants. Piège : quadrillage orange
function hachure (g, x, y, t, genre) {
  const piege = genre === 'pieges'
  if (t < 9) { // trop petit pour des traits
    const c = Math.max(t, 3)
    g.globalAlpha = 0.45; g.fillStyle = CAT[genre].color; g.fillRect(x + (t - c) / 2, y + (t - c) / 2, c, c); g.globalAlpha = 1
    return
  }
  g.save()
  g.beginPath(); g.rect(x, y, t, t); g.clip()
  g.globalAlpha = 0.18; g.fillStyle = CAT[genre].color; g.fillRect(x, y, t, t)
  g.globalAlpha = 0.8; g.strokeStyle = CAT[genre].color; g.lineWidth = Math.max(1, t / (piege ? 20 : 14))
  g.beginPath()
  for (let d = -t; d < t; d += Math.max(4, t / 3)) {
    g.moveTo(x + d, y + t); g.lineTo(x + d + t, y)
    if (piege) { g.moveTo(x + d, y); g.lineTo(x + d + t, y + t) }
  }
  g.stroke()
  g.restore()
}

function peint () {
  const c = toile.value
  const { w, h } = taille.value
  if (!c || !w || !h) return
  const dpr = window.devicePixelRatio || 1
  if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr) }
  const g = c.getContext('2d')
  g.setTransform(dpr, 0, 0, dpr, 0, 0)
  const coul = couleurs.value
  const encre = coul['on-surface']
  const t = pas()
  const X = (x) => (x - vue.value.x - 0.5) * t + w / 2 // bord gauche de la case
  const Y = (y) => (vue.value.y - y - 0.5) * t + h / 2 // bord haut
  const x0 = Math.floor(vue.value.x - w / 2 / t); const x1 = Math.ceil(vue.value.x + w / 2 / t)
  const y0 = Math.floor(vue.value.y - h / 2 / t); const y1 = Math.ceil(vue.value.y + h / 2 / t)
  g.fillStyle = coul.surface; g.fillRect(0, 0, w, h)

  // Quadrillage, plus marqué toutes les 10 cases et sur les axes
  g.strokeStyle = encre
  for (const [a, b, trait] of [[x0, x1, (v) => { g.moveTo(X(v), 0); g.lineTo(X(v), h) }], [y0, y1, (v) => { g.moveTo(0, Y(v)); g.lineTo(w, Y(v)) }]]) {
    for (const [pasTrait, alpha] of [...(bloc.value === 1 ? [[1, 0.08]] : []), [10, bloc.value === 1 ? 0.22 : 0.12]]) {
      g.globalAlpha = alpha; g.lineWidth = 1; g.beginPath()
      for (let v = Math.ceil(a / pasTrait) * pasTrait; v <= b; v += pasTrait) trait(v)
      g.stroke()
    }
  }
  g.globalAlpha = 0.06; g.fillStyle = encre
  g.fillRect(X(0), 0, t, h); g.fillRect(0, Y(0), w, t)
  g.globalAlpha = 1

  const dedans = (x, y) => x >= x0 && x <= x1 && y >= y0 && y <= y1
  for (const k of props.trous.keys()) {
    const x = Math.round(k / 10000); const y = k - x * 10000
    if (dedans(x, y)) hachure(g, X(x), Y(y), t, 'danger')
  }
  const visibles = [...props.cases.values()].filter((v) => dedans(v.x, v.y))
  for (const v of visibles) if (v.danger === 'pieges' || (v.danger && !props.trous.has(cle(v.x, v.y)))) hachure(g, X(v.x), Y(v.y), t, v.danger)

  g.textAlign = 'center'; g.textBaseline = 'middle'
  const b = bloc.value
  const boites = new Map() // clé de zone -> [centre x, centre y, côté], pour y accrocher la diplomatie
  for (const [k, a] of zones.value) {
    if (a.x + b <= x0 || a.x > x1 || a.y < y0 || a.y - b >= y1) continue
    let gr = a.gr.filter(([c]) => c !== 'danger' || t >= 16)
    if (!gr.length) continue
    const reste = b > 1 && gr.length > 4 ? gr.slice(3).reduce((n, [, l]) => n + l, 0) : 0
    gr = gr.slice(0, reste ? 3 : 4)
    const cotes = gr.length > 1 ? 2 : 1
    const cote = b === 1 ? t : Math.min(b * t, cotes > 1 ? 52 : 30)
    // Une zone est dessinée au milieu de ce qu'elle contient, sans déborder sur ses voisines
    const bx = borne(X(a.mx) + t / 2, X(a.x) + cote / 2, X(a.x) + b * t - cote / 2)
    const by = borne(Y(a.my) + t / 2, Y(a.y) + cote / 2, Y(a.y) + b * t - cote / 2)
    boites.set(k, [bx, by, cote])
    const s = cote / cotes
    const place = (i) => [bx - cote / 2 + s * (i % cotes + 0.5), gr.length < 3 ? by : by - cote / 2 + s * (Math.floor(i / cotes) + 0.5)]
    gr.forEach(([c, nb, vu], i) => {
      const [cx, cy] = place(i)
      const ic = icones[c]
      if (s >= 14 && ic?.complete && ic.naturalWidth) {
        const r = ic.naturalWidth / ic.naturalHeight
        const m = s * 0.72
        const iw = r > 1 ? m : m * r; const ih = r > 1 ? m / r : m
        g.fillStyle = CAT[c].color; g.globalAlpha = (c === 'membres' ? 0.5 : 0.22) * opacite(vu)
        g.beginPath(); g.arc(cx, cy, s * 0.46, 0, 7); g.fill()
        g.globalAlpha = opacite(vu)
        g.drawImage(ic, cx - iw / 2, cy - ih / 2, iw, ih)
        if (nb > 1 && s >= 18) {
          const f = Math.max(9, Math.min(13, s * 0.36))
          g.font = `700 ${f}px 'Inter Variable', sans-serif`
          const l = g.measureText(nb).width + 6
          g.fillStyle = CAT[c].color; g.beginPath(); g.roundRect(cx + s / 2 - l - 1, cy + s / 2 - f - 3, l, f + 3, 4); g.fill()
          g.fillStyle = '#fff'; g.fillText(nb, cx + s / 2 - l / 2 - 1, cy + s / 2 - f / 2 - 1)
        }
      } else {
        g.globalAlpha = opacite(vu); g.fillStyle = CAT[c].color
        g.beginPath(); g.arc(cx, cy, Math.max(1.6, s * (nb > 1 ? 0.46 : 0.36)), 0, 7); g.fill()
      }
    })
    g.globalAlpha = 1
    if (reste) {
      const [cx, cy] = place(3)
      g.font = "700 10px 'Inter Variable', sans-serif"; g.fillStyle = encre; g.globalAlpha = 0.75; g.fillText('+' + reste, cx, cy); g.globalAlpha = 1
    }
  }

  // Diplomatie : losange pour un ennemi, cercle sinon (pointillé pour « à surveiller »), avec un liseré pour ressortir partout
  const faites = new Set()
  for (const [k, statut] of props.marques) {
    const x = Math.round(k / 10000); const y = k - x * 10000
    const z = coinZone(x, y, b)
    const kz = cle(z.x, z.y)
    const boite = boites.get(kz)
    if (!boite || faites.has(kz)) continue // une marque par zone, la plus urgente : elles arrivent dans cet ordre
    faites.add(kz)
    // Sur une case, la marque l'entoure ; sur une zone, petite marque au coin
    const [cx, cy] = b === 1 ? boite : [boite[0] - boite[2] / 2 + 3, boite[1] - boite[2] / 2 + 3]
    const r = (b === 1 ? Math.max(7, t * 0.56) : 5) * (statut === 'ennemi' ? 1.25 : 1)
    g.beginPath()
    if (statut === 'ennemi') { g.moveTo(cx, cy - r); g.lineTo(cx + r, cy); g.lineTo(cx, cy + r); g.lineTo(cx - r, cy); g.closePath() } else g.arc(cx, cy, r, 0, 7)
    g.strokeStyle = coul.surface; g.lineWidth = 5; g.stroke()
    g.setLineDash(statut === 'surveille' ? [5, 3] : [])
    g.strokeStyle = STATUTS[statut].color; g.lineWidth = 2.5; g.stroke(); g.setLineDash([])
  }

  if (props.trajet) {
    const C = (p) => [X(p.x) + t / 2, Y(p.y) + t / 2]
    const trait = (points, pointille) => {
      g.setLineDash(pointille ? [9, 6] : []); g.lineJoin = g.lineCap = 'round'
      for (const [coulTrait, epais] of [[coul.surface, 7], [TRAJET, 3.5]]) {
        g.strokeStyle = coulTrait; g.lineWidth = epais
        g.beginPath(); points.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](...C(p))); g.stroke()
      }
      g.setLineDash([])
    }
    const et = props.trajet.etapes
    for (const e of et) trait(e.cases || [e.de, e.a], e.type !== 'marche') // pointillé : T.G.V.
    const bornes = et.length ? [et[0].de, ...et.map((e) => e.a)] : []
    g.font = "700 11px 'Inter Variable', sans-serif"
    bornes.forEach((p, i) => {
      const [cx, cy] = C(p)
      g.fillStyle = coul.surface; g.beginPath(); g.arc(cx, cy, 11, 0, 7); g.fill()
      g.fillStyle = TRAJET; g.beginPath(); g.arc(cx, cy, 9.5, 0, 7); g.fill()
      g.fillStyle = '#fff'; g.fillText(i === 0 ? 'D' : i === bornes.length - 1 ? 'A' : i, cx, cy + 0.5)
    })
  }

  if (props.moi && dedans(props.moi.x, props.moi.y)) {
    g.strokeStyle = coul.primary; g.lineWidth = 3
    g.beginPath(); g.arc(X(props.moi.x) + t / 2, Y(props.moi.y) + t / 2, Math.max(8, t * 0.72), 0, 7); g.stroke()
  }
  if (props.choix) {
    g.strokeStyle = encre; g.lineWidth = 2
    const cote = t * (props.choix.b || 1)
    g.strokeRect(X(props.choix.x) - 1, Y(props.choix.y) - 1, cote + 2, cote + 2)
  }

  // Règles de coordonnées, en haut et à gauche
  const ecart = [1, 2, 5, 10, 20].find((v) => v * t >= 34) || 20
  g.fillStyle = coul['surface-light']
  g.fillRect(0, 0, w, REGLE); g.fillRect(0, 0, REGLE + 10, h)
  g.fillStyle = encre; g.font = "600 11px 'Inter Variable', sans-serif"
  for (let v = Math.ceil(x0 / ecart) * ecart; v <= x1; v += ecart) { const p = X(v) + t / 2; if (p > REGLE + 22) g.fillText(v, p, REGLE / 2) }
  for (let v = Math.ceil(y0 / ecart) * ecart; v <= y1; v += ecart) { const p = Y(v) + t / 2; if (p > REGLE + 8) g.fillText(v, (REGLE + 10) / 2, p) }
}

/** Image PNG de la carte affichée, avec une légende en bas */
function png (legende) {
  peint()
  const src = toile.value
  const dpr = src.width / taille.value.w
  const c = document.createElement('canvas')
  c.width = src.width; c.height = src.height + Math.round(26 * dpr)
  const g = c.getContext('2d')
  g.fillStyle = couleurs.value['surface-light']; g.fillRect(0, 0, c.width, c.height)
  g.drawImage(src, 0, 0)
  g.scale(dpr, dpr); g.fillStyle = couleurs.value['on-surface']; g.textBaseline = 'middle'; g.font = "600 12px 'Inter Variable', sans-serif"
  g.fillText(legende, 10, taille.value.h + 14, taille.value.w - 20)
  return new Promise((resolve, reject) => c.toBlob((b) => (b ? resolve(b) : reject(new Error('image vide'))), 'image/png'))
}
defineExpose({ png })

let observe = null
onMounted(() => {
  observe = new ResizeObserver(([e]) => { taille.value = { w: e.contentRect.width, h: e.contentRect.height } })
  observe.observe(boite.value)
})
onBeforeUnmount(() => { observe?.disconnect(); cancelAnimationFrame(prevu) })
</script>

<style scoped>
.carte { position: relative; overflow: hidden; border: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); border-radius: 14px; background: rgb(var(--v-theme-surface)); }
canvas { display: block; width: 100%; height: 100%; touch-action: none; cursor: grab; }
canvas:active { cursor: grabbing; }
canvas:focus-visible { outline: 2px solid rgb(var(--v-theme-primary)); outline-offset: -2px; }
.bulle { position: absolute; pointer-events: none; z-index: 2; max-width: 230px; padding: 4px 9px; border-radius: 8px; font-size: 0.78rem; line-height: 1.35; background: rgb(var(--v-theme-surface-variant)); color: rgb(var(--v-theme-on-surface-variant)); }
.zoom { position: absolute; right: 10px; bottom: 10px; display: flex; flex-direction: column; gap: 6px; }
</style>
