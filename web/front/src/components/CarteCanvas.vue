<template>
  <div ref="boite" class="carte">
    <canvas
      ref="toile" tabindex="0" role="application"
      :aria-label="`Carte du Hall, centrée sur ${Math.round(vue.x)} / ${Math.round(vue.y)}. Flèches pour se déplacer, plus et moins pour zoomer.`"
      @pointerdown="appuie" @pointermove="bouge" @pointerup="relache" @pointercancel="annule" @pointerleave="survol = null" @contextmenu.prevent
      @wheel.prevent="roule" @keydown="clavier"
    />
    <div v-if="survol" class="bulle" :style="{ left: survol.px + 'px', top: survol.py + 'px', transform: survol.haut ? 'translateY(-100%)' : undefined }">
      <b>{{ survol.titre }}</b><div v-if="survol.trous">Trou de météorite (jusqu'à N {{ survol.trous }})</div>
      <template v-for="[k, l] in survol.groupes" :key="k">
        <div class="cat"><v-icon v-if="k.endsWith(FANTOME)" :icon="mdiGhost" size="13" :color="CAT[k].color" class="mr-1" /><span v-else class="rond" :style="{ background: CAT[k].color }" />{{ CAT[k].des[0].toUpperCase() + CAT[k].des.slice(1) }}</div>
        <div v-for="e in l" :key="e.genre + e.id" class="el">{{ ligne(e) }}, <span class="pos">{{ survol.tas ? `${e.x} / ${e.y} / ${e.n}` : `N ${e.n}` }}</span><template v-if="heure && !SANS_DATE.has(e.genre)">, vu {{ vuParLe(heure, e) }}</template></div>
      </template>
      <div v-if="survol.reste" class="cat">et {{ survol.reste }} de plus</div>
    </div>
    <!-- Texte d'une zone (clic droit glissé) ou d'une flèche (Ctrl + clic glissé) ; clic droit dessus pour la reprendre -->
    <form v-if="edition && ouverte" class="note-zone" :style="{ left: edition.px + 'px', top: edition.py + 'px' }" @submit.prevent="valideZone" @keydown.esc.prevent="fermeZone(true)" @pointerdown="prendFenetre" @pointermove="tireFenetre" @pointerup="fenetre = null" @pointercancel="fenetre = null">
      <v-icon :icon="mdiDragVertical" size="18" class="prise" title="Déplacer cette fenêtre" />
      <input ref="saisieZone" v-model="edition.texte" maxlength="200" placeholder="Texte (facultatif)" aria-label="Texte de l'annotation">
      <v-btn type="submit" size="x-small" variant="flat" color="primary">OK</v-btn>
      <v-btn size="x-small" variant="text" color="error" @click="retireZone">Retirer</v-btn>
      <div class="teinte">
        <input type="color" :value="ouverte.couleur || ZONE" aria-label="Couleur" title="Couleur" @input="teint($event.target.value)">
        <label>Opacité <input type="range" min="0" max="100" step="2" :value="Math.round(100 * alphaDe(ouverte))" @input="retouche({ alpha: Math.max($event.target.value / 100, ouverte.fleche ? 0.1 : 0) })"></label>
        <v-btn v-if="ouverte.fleche" size="x-small" variant="tonal" :aria-label="`Pointe : ${POINTES[ouverte.fleche][1]}. Changer de côté`" :title="`Pointe : ${POINTES[ouverte.fleche][1]}`" @click="retouche({ fleche: ouverte.fleche % 4 + 1 })"><v-icon :icon="POINTES[ouverte.fleche][0]" size="18" :style="{ transform: `rotate(${angleDe(ouverte)}rad)` }" /></v-btn>
        <v-btn v-else size="x-small" variant="tonal" @click="remplace(ouverte.rond ? enPolygone(ouverte) : enRond(ouverte))">{{ ouverte.rond ? 'Polygone' : 'Cercle' }}</v-btn>
      </div>
    </form>
    <div class="astuce" aria-hidden="true">Double clic : trajet | clic droit glissé : zone (en boucle : forme libre) | Ctrl + clic glissé : flèche | clic droit dessus : modifier (Suppr : retirer) | Ctrl + Z / Y : annuler / rétablir</div>
    <div class="zoom">
      <v-btn icon size="small" elevation="2" aria-label="Zoomer" @click="zoome(1.5)"><v-icon :icon="mdiPlus" /></v-btn>
      <v-btn icon size="small" elevation="2" aria-label="Dézoomer" @click="zoome(1 / 1.5)"><v-icon :icon="mdiMinus" /></v-btn>
    </div>
  </div>
</template>

<script setup>
// Dessin de la carte. La vue : { x, y } au centre, { z } cases visibles dans la plus petite dimension.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowReactive, shallowRef, watch } from 'vue'
import { useTheme } from 'vuetify'
import { mdiArrowLeft, mdiArrowLeftRight, mdiArrowRight, mdiDragVertical, mdiGhost, mdiMinus, mdiPlus } from '@mdi/js'
import { CAT, CATEGORIES, FANTOME, STATUTS, VUE_MAX, amas, cle, groupes, niveau, vuParLe } from '../lib/carte'
import { image } from '../lib/images'
import { COULEUR as ZONE, POINTS_MAX, avecChemin, avecContour, avecRond, boucle, centre, chemin, contour, dedans as dansContour, demi, deplace, distanceSegment, enPolygone, enRond, mesure, versLien } from '../lib/zones'

const vue = defineModel('vue', { type: Object, required: true })
const props = defineProps({
  cases: { type: Map, required: true },
  trous: { type: Map, required: true },
  moi: { type: Object, default: null },
  heure: { type: String, default: null }, // du chargement ; absente sur la carte communautaire, qui ne dit que le jour
  trajet: { type: Object, default: null }, // { etapes } de lib/trajet.js
  marques: { type: Map, required: true }, // clé de case -> statut de diplomatie
  choix: { type: Object, default: null }, // case { x, y } ou tas { x, y, cases } sélectionné
  liens: { type: Array, default: () => [] }, // [[x, y, n, xd, yd, nd]] : portails de la case choisie et leur sortie
})
const emit = defineEmits(['choisir', 'double'])
// Annotations : voir lib/zones.js
const zones = defineModel('zones', { type: Array, default: () => [] })
const TEINTES = [ZONE, '#e4572e', '#1b998b', '#2e86de', '#d89a00', '#c2185b', '#5c8001', '#8d6e63', '#00838f', '#7b3fe4']
let derniere = zones.value.findLast((z) => z.couleur)?.couleur || ZONE // une nouvelle annotation reprend la dernière couleur choisie
const teinteSuivante = (c) => TEINTES[(TEINTES.indexOf(c) + 1) % TEINTES.length]

const SANS_DATE = new Set(['lieux', 'pieges'])
const REGLE = 22
const FORME_FANTOME = new Path2D(mdiGhost)
const TRAJET = '#1565d8'
const PORTAIL = '#8e5bb5' // le violet des icônes de portail
const Z_MIN = 8
const DOUBLE = 250 // ms entre deux clics
const ICONE = 20 // pixels : la pastille d'une icône seule sur la carte dézoomée
// Dans une case, les icônes grandissent avec elle sans la remplir ni se toucher : [part de la case, centres], selon leur nombre
const COINS = [[0.24, 0.24], [0.76, 0.24], [0.24, 0.76], [0.76, 0.76]]
const PLACES = [null, [0.7, [[0.5, 0.5]]], [0.54, [[0.28, 0.28], [0.72, 0.72]]], [0.44, COINS], [0.44, COINS]]
const LIMITE = 1000
const boite = ref(null)
const toile = ref(null)
const survol = shallowRef(null)
const taille = ref({ w: 0, h: 0 })
const theme = useTheme()
const couleurs = computed(() => theme.current.value.colors)
const parchemin = computed(() => theme.name.value === 'mh')
const borne = (v, a, b) => Math.min(b, Math.max(a, v))
// Pixels par case : z × z cases autour du centre, entières, sans ce que les règles recouvrent
const pas = (z = vue.value.z) => Math.max(1, Math.min(taille.value.w - 2 * (REGLE + 10), taille.value.h - 2 * REGLE)) / z

// Cases lisibles : chacune est dessinée. Sinon, des tas, recalculés par paliers de zoom pour ne pas bouger sans cesse
const palier = computed(() => { const t = pas(); return t >= 20 ? 0 : 1.2 ** Math.round(Math.log(t) / Math.log(1.2)) })
const tas = computed(() => (palier.value ? amas(props.cases, palier.value, borne(Math.min(taille.value.w, taille.value.h) / 560, 0.75, 1)) : []))
const tasDe = computed(() => new Map(tas.value.flatMap((a) => a.cases.map((c) => [cle(c.x, c.y), a])))) // clé de case -> son tas

const icones = {}
for (const c of CATEGORIES) {
  if (!c.icon) continue
  const i = new Image()
  i.onload = dessine
  i.src = image(c.icon)
  icones[c.key] = i
}
icones.membres = icones.trolls
icones.portailsCoterie = icones.portails; icones.piegesCoterie = icones.pieges
icones.entree = new Image(); icones.entree.onload = dessine; icones.entree.src = image('entree-de-portail')
const entree = (e) => /^Portail\b/.test(e.nom || '')   // la botte y entre ; sorties, gares et téléporteurs : la botte en sort

function change (v) {
  const n = { ...vue.value, ...v }
  vue.value = { x: borne(n.x, -LIMITE, LIMITE), y: borne(n.y, -LIMITE, LIMITE), z: borne(n.z, Z_MIN, VUE_MAX) }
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
let premier = null // premier clic d'un éventuel double clic
const pos = (e) => { const r = toile.value.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top] }
// --- Zones : clic droit glissé pour tracer, clic droit sur une zone pour changer son texte ou la retirer ---
let trace = null // { id, a, b, fleche, chemin } en cases, pendant le tracé
let droitPremier = null // premier clic droit sur une zone : un second, vite, change sa couleur
let redim = null // { id, i, z, prise, de } : ce qu'on tire de l'annotation ouverte (voir priseSous)
const edition = ref(null) // { i, texte, nouvelle, px, py }
const saisieZone = ref(null)
/** Curseur dans la saisie, à la fin du texte : Suppr n'y a alors rien à effacer et retire l'annotation */
function vaSaisir () {
  const c = saisieZone.value
  if (!c || c === document.activeElement) return
  c.focus({ preventScroll: true }); c.setSelectionRange(c.value.length, c.value.length)
}
const dansChamp = (c) => c.closest?.('input:not([type=color], [type=range]), textarea, [contenteditable], [role=dialog]')
function suppr (e) {
  if (e.key !== 'Delete' || !ouverte.value) return
  const c = e.target
  if (c === saisieZone.value ? c.selectionStart < c.value.length : dansChamp(c)) return
  e.preventDefault(); retireZone()
}
const ouverte = computed(() => edition.value && zones.value[edition.value.i])

// Ctrl+Z annule et Ctrl+Y rétablit les changements des annotations, d'où qu'ils viennent (carte, saisie, calques).
// Un geste compte pour un seul : jusqu'au relâchement de la souris, ou 0,4 s sans changement (clavier, couleur)
const passe = shallowReactive([])
const futur = shallowReactive([])
let rejoue = false // le prochain changement vient d'ici : il ne s'enregistre pas
let geste = false
let appuye = false
let finGeste = null
watch(zones, (l, avant) => {
  if (rejoue) { rejoue = false; return }
  if (versLien(l) === versLien(avant)) return
  if (!geste) { passe.push(avant); if (passe.length > 100) passe.shift() }
  futur.length = 0; geste = true
  clearTimeout(finGeste); finGeste = setTimeout(() => { if (!appuye) geste = false }, 400)
})
const presse = () => { geste = false; appuye = true }
const lache = () => { appuye = false; setTimeout(() => { geste = false }) } // après le changement que fait ce relâchement
// Texte tapé, pas encore enregistré : c'est lui qu'on annule d'abord
const frappe = computed(() => !!ouverte.value && edition.value.texte !== (ouverte.value.texte || ''))
const texteEnregistre = () => { if (ouverte.value) edition.value = { ...edition.value, texte: ouverte.value.texte || '' } }
const peutAnnuler = computed(() => passe.length > 0 || frappe.value)
const peutRetablir = computed(() => futur.length > 0 && !frappe.value)
function reprend (annule) {
  if (annule && frappe.value) return texteEnregistre()
  const [de, vers] = annule ? [passe, futur] : [futur, passe]
  if (!de.length || appuye) return
  vers.push(zones.value); rejoue = true; geste = false
  zones.value = de.pop()
  nextTick(texteEnregistre)
}
function historique (e) {
  const k = e.key.toLowerCase()
  if (!(e.ctrlKey || e.metaKey) || e.altKey || (k !== 'z' && k !== 'y')) return
  const annule = k === 'z' && !e.shiftKey
  // Dans un champ, le navigateur annule la frappe ; dans la saisie, seulement tant que le texte tapé n'est pas enregistré
  if (e.target === saisieZone.value ? frappe.value : dansChamp(e.target)) return
  if (!(annule ? passe : futur).length) return
  e.preventDefault(); reprend(annule)
}
const POINTES = { 1: [mdiArrowRight, 'à l\'arrivée'], 2: [mdiArrowLeft, 'au départ'], 3: [mdiArrowLeftRight, 'des deux côtés'], 4: [mdiMinus, 'aucune'] }
const angleDe = (z) => Math.atan2(z.y0 - z.y1, z.x1 - z.x0) // à l'écran, où les Y descendent
const alphaDe = (z) => z.alpha ?? (z.fleche ? 1 : 0.12)   // d'une zone : son fond ; d'une flèche : tout
const remplace = (n) => { const { i } = edition.value; zones.value = zones.value.map((z, j) => (j === i ? n : z)) }
const teint = (couleur) => { derniere = couleur; retouche({ couleur }) }
const retouche = (v) => remplace({ ...ouverte.value, ...v })
const caseSous = (p) => { const { x, y } = ici(...p); return { x: Math.round(x), y: Math.round(y) } }
const zoneDe = (a, b) => ({ x0: Math.min(a.x, b.x), y0: Math.min(a.y, b.y), x1: Math.max(a.x, b.x), y1: Math.max(a.y, b.y) })
const pixelsDe = (z) => [(z.x0 - vue.value.x - 0.5) * pas() + taille.value.w / 2, (vue.value.y - z.y1 - 0.5) * pas() + taille.value.h / 2]
function cadreDe (z) {
  if (!z.fleche) return z
  const [xs, ys] = [0, 1].map((k) => chemin(z).map((q) => q[k]))
  return zoneDe({ x: Math.min(...xs), y: Math.min(...ys) }, { x: Math.max(...xs), y: Math.max(...ys) })
}
const centreDe = (x, y) => [(x - vue.value.x) * pas() + taille.value.w / 2, (vue.value.y - y) * pas() + taille.value.h / 2]
/** Annotation affichée sous un point, la plus en avant : les flèches d'abord (à 8 pixels près), trop fines pour être visées à travers une zone */
function annotationSous (p) {
  const f = zones.value.findLastIndex((z) => {
    if (!z.fleche || z.cache) return false
    const pts = chemin(z).map((q) => centreDe(...q))
    return pts.slice(1).some((q, i) => distanceSegment(p, pts[i], q) <= 8)
  })
  const { x, y } = ici(...p)
  return f >= 0 ? f : zones.value.findLastIndex((z) => !z.fleche && !z.cache && !z.carte && dansContour([x, y], contour(z)))
}
// La zone est passée telle quelle : un modèle du parent ne se met à jour qu'au rendu suivant
function ouvreZone (i, nouvelle, zone = zones.value[i]) {
  if (!zone) { edition.value = null; return }
  const cadre = cadreDe(zone)
  const [px, py] = pixelsDe(cadre)
  const bas = py + (cadre.y1 - cadre.y0 + 1) * pas() + 10
  const memes = edition.value?.i === i && edition.value
  if (memes?.fixe) { edition.value = { ...memes, nouvelle }; nextTick(vaSaisir); return } // fenêtre déplacée à la main : elle reste là
  edition.value = { i, texte: memes ? memes.texte : zone.texte || '', nouvelle, px: borne(px, 4, taille.value.w - 300), py: borne(py < 78 && bas < taille.value.h - 70 ? bas : py - 74, 4, Math.max(4, taille.value.h - 70)) }   // dessus, ou dessous faute de place
  nextTick(vaSaisir)
}
let fenetre = null // { id, x, y } : la fenêtre de saisie tirée à la souris, par ailleurs que ses champs et boutons
function prendFenetre (e) {
  if (e.button > 0 || e.target.closest('input, button, label')) return
  e.preventDefault(); e.currentTarget.setPointerCapture(e.pointerId)
  fenetre = { id: e.pointerId, x: e.clientX - edition.value.px, y: e.clientY - edition.value.py }
}
function tireFenetre (e) {
  if (fenetre?.id !== e.pointerId || !edition.value) return
  const f = e.currentTarget
  edition.value = { ...edition.value, fixe: true, px: borne(e.clientX - fenetre.x, 0, Math.max(0, taille.value.w - f.offsetWidth)), py: borne(e.clientY - fenetre.y, 0, Math.max(0, taille.value.h - f.offsetHeight)) }
}
function valideZone () {
  const { i, texte } = edition.value
  zones.value = zones.value.map((z, j) => (j === i ? { ...z, texte: texte.trim() } : z))
  edition.value = null
}
/** Choisie dans la liste des calques : ouverte, et amenée sous les yeux ; masquée, elle se montre tant qu'elle est ouverte */
function choisitZone (i) {
  if (edition.value && edition.value.i !== i) valideZone()
  const z = zones.value[i]
  const [x, y] = z.fleche ? mesure(chemin(z)).mi : z.rond || centre(contour(z))
  if (!voit(x, y)) vue.value = { ...vue.value, x: Math.round(x), y: Math.round(y) }
  ouvreZone(i, false)
}
function fermeZone (annule) { if (annule && edition.value?.nouvelle) retireZone(); else edition.value = null }
function retireZone () { const { i } = edition.value; zones.value = zones.value.filter((_, j) => j !== i); edition.value = null }
/** Titre d'une annotation, en pixels : centre, largeur, hauteur. À sa place d'origine tant qu'on ne l'a pas déplacé,
    à la taille de l'annotation (sans en déborder) tant qu'on ne l'a pas agrandi */
function titreDe (z, texte) {
  const g = toile.value.getContext('2d')
  g.save(); g.font = policeTitre(100); const large = g.measureText(texte).width / 100; g.restore()
  const cadre = [z.x1 - z.x0 + 1, z.y1 - z.y0 + 1].map((v) => v * pas())
  const trait = z.fleche && mesure(chemin(z)); const long = trait && trait.long * pas()
  const f = z.corps ? borne(z.corps * pas(), 8, 200)
    : z.fleche ? borne(Math.min(0.08 * long, 0.6 * long / large), 11, 200)
      : borne(Math.min(0.16 * cadre[1], (z.pts || z.rond ? 0.65 * cadre[0] : cadre[0] - 10) / large), 11, 200)
  const l = large * f
  let c
  if (z.titre) c = centreDe(...z.titre)
  else if (z.fleche) c = centreDe(...trait.mi)
  else if (z.pts || z.rond) c = centreDe(...(z.rond || centre(z.pts)))
  else { const [px, py] = pixelsDe(z); c = [px + 5 + l / 2, py + 5 + f / 2] }
  return { cx: c[0], cy: c[1], l, f }
}
const policeTitre = (f) => `700 ${f}px 'Inter Variable', sans-serif`
const coinTitre = (t) => [t.cx + t.l / 2 + 5, t.cy + t.f / 2 + 5]
const pres = (p, q, d) => Math.hypot(p[0] - q[0], p[1] - q[1]) <= d
const milieu = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
const MILIEU_MIN = 40 // pixels : en dessous, un bord n'a pas de poignée au milieu
/** Ce qu'on attraperait de l'annotation ouverte à ce point : { sommet } (angle, ou nœud d'une flèche), { corps } ou { titre },
    { ajoute } (le milieu d'un bord : un angle de plus), { arete }, { rayon } d'un cercle, ou null */
function priseSous (p) {
  const z = ouverte.value
  if (!z) return null
  const t = edition.value.texte.trim() && titreDe(z, edition.value.texte)
  const pts = z.rond ? [] : (z.fleche ? chemin(z) : contour(z)).map((q) => centreDe(...q))
  const sommet = pts.findLastIndex((q) => pres(q, p, 8))
  const bords = pts.map((a, i) => [a, pts[(i + 1) % pts.length]]).slice(0, z.fleche ? -1 : undefined)
  const ajoute = pts.length < POINTS_MAX ? bords.findIndex(([a, b]) => !pres(a, b, MILIEU_MIN) && pres(milieu(a, b), p, 7)) : -1
  if (z.fleche) { // ses nœuds avant son titre, qui est posé dessus
    if (sommet >= 0) return { sommet }
    if (ajoute >= 0) return { ajoute }
  }
  if (t && pres(coinTitre(t), p, 7)) return { corps: true }
  if (sommet >= 0) return { sommet }
  if (t && Math.abs(p[0] - t.cx) <= t.l / 2 + 3 && Math.abs(p[1] - t.cy) <= t.f / 2 + 3) return { titre: true }
  if (z.rond) { const [cx, cy] = centreDe(...z.rond); return Math.abs(Math.hypot(p[0] - cx, p[1] - cy) - z.rond[2] * pas()) <= 7 ? { rayon: true } : null }
  if (z.fleche) return null
  if (ajoute >= 0) return { ajoute }
  const arete = bords.findIndex(([a, b]) => distanceSegment(p, a, b) <= 6)
  return arete >= 0 ? { arete } : null
}
function curseurDe (c) {
  if (!c) return edition.value ? 'move' : ''
  if (c.rayon) return 'ew-resize'
  if (c.corps) return 'nwse-resize'
  if (c.ajoute !== undefined) return 'copy'
  return c.arete !== undefined && !ouverte.value.pts ? (c.arete % 2 ? 'ew-resize' : 'ns-resize') : 'move'
}
/** L'annotation `z` du début du geste, sa prise amenée en p */
function tire ({ z, prise, de, t }, p) {
  const { x, y } = ici(...p); const d = ici(...de)
  if (prise.titre) { const c = ici(t.cx + p[0] - de[0], t.cy + p[1] - de[1]); return { ...z, titre: [dixieme(c.x), dixieme(c.y)] } }
  if (prise.corps) {
    const f = borne(t.f * Math.hypot(p[0] - t.cx, p[1] - t.cy) / Math.hypot(de[0] - t.cx, de[1] - t.cy), 8, 200); const c = ici(t.cx, t.cy)
    return { ...z, titre: z.titre || [dixieme(c.x), dixieme(c.y)], corps: borne(Math.round(f / pas() * 100) / 100, 0.01, 100) }
  }
  if (prise.rayon) return avecRond(z, [z.rond[0], z.rond[1], Math.max(0.5, demi(Math.hypot(x - z.rond[0], y - z.rond[1])))])
  if (z.fleche) { // un nœud de plus, ou celui qu'on tire : au centre d'une case
    const n = chemin(z); const neuf = prise.ajoute !== undefined
    n.splice(neuf ? prise.ajoute + 1 : prise.sommet, neuf ? 0 : 1, [Math.round(x), Math.round(y)])
    return avecChemin(z, n)
  }
  const pts = contour(z).map((q) => [...q])
  if (prise.sommet !== undefined) { pts[prise.sommet] = [demi(x), demi(y)]; return avecContour(z, pts) }
  if (prise.ajoute !== undefined) { pts.splice(prise.ajoute + 1, 0, [demi(x), demi(y)]); return avecContour(z, pts) }
  const k = prise.arete
  if (!z.pts) { // un bord de rectangle : il reste rectangle, en cases entières. Bords : haut, droite, bas, gauche
    const c = [Math.round(x), Math.round(y)]
    return { ...z, ...[{ y1: Math.max(c[1], z.y0) }, { x1: Math.max(c[0], z.x0) }, { y0: Math.min(c[1], z.y1) }, { x0: Math.min(c[0], z.x1) }][k] }
  }
  for (const i of [k, (k + 1) % pts.length]) pts[i] = [demi(pts[i][0] + x - d.x), demi(pts[i][1] + y - d.y)]
  return avecContour(z, pts)
}
const dixieme = (v) => Math.round(v * 10) / 10
function appuie (e) {
  const prise = e.button === 0 && priseSous(pos(e))
  if (prise) {
    toile.value.setPointerCapture(e.pointerId)
    redim = { id: e.pointerId, i: edition.value.i, z: ouverte.value, prise, de: pos(e), t: titreDe(ouverte.value, edition.value.texte) }
    survol.value = null
    return
  }
  if (e.button === 2 || (e.button === 0 && e.ctrlKey)) {
    toile.value.setPointerCapture(e.pointerId)
    trace = { id: e.pointerId, p: pos(e), a: caseSous(pos(e)), b: caseSous(pos(e)), glisse: false, fleche: e.ctrlKey, edite: e.button === 2 && !!edition.value, chemin: [[ici(...pos(e)).x, ici(...pos(e)).y]] }
    survol.value = null
    return
  }
  if (e.button > 0) return
  toile.value.setPointerCapture(e.pointerId)
  doigts.set(e.pointerId, pos(e))
  depart = doigts.size === 1 ? { p: pos(e), glisse: false, z: ouverte.value } : { glisse: true }
}
function bouge (e) {
  const p = pos(e)
  if (trace?.id === e.pointerId) {
    if (trace.edite) return // une annotation est ouverte : ce clic droit n'en trace pas d'autre
    trace.glisse ||= Math.hypot(p[0] - trace.p[0], p[1] - trace.p[1]) > 6
    trace.b = caseSous(p)
    if (!trace.fleche) { const { x, y } = ici(...p); trace.chemin.push([x, y]); trace.pts = trace.glisse ? boucle(trace.chemin, Math.max(0.5, 5 / pas())) : null }
    dessine(); return
  }
  if (redim?.id === e.pointerId) {
    const z = tire(redim, p)
    zones.value = zones.value.map((v, j) => (j === redim.i ? z : v))
    ouvreZone(redim.i, edition.value?.nouvelle, z)
    return
  }
  if (e.pointerType === 'mouse' && !doigts.size) toile.value.style.cursor = curseurDe(priseSous(p))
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
    if (depart?.z && edition.value) { // une annotation est ouverte : c'est elle qui bouge, par cases entières
      const z = deplace(depart.z, Math.round((p[0] - depart.p[0]) / pas()), Math.round((depart.p[1] - p[1]) / pas()))
      remplace(z); ouvreZone(edition.value.i, edition.value.nouvelle, z)
    } else change({ x: vue.value.x - (p[0] - avant[0]) / pas(), y: vue.value.y + (p[1] - avant[1]) / pas() })
  }
  doigts.set(e.pointerId, p)
}
function relache (e) {
  if (redim?.id === e.pointerId) {
    // Un angle ou un nœud lâché sur son voisin disparaît
    const f = zones.value[redim.i]; const n = f?.fleche && chemin(f); const s = redim.prise.sommet ?? redim.prise.ajoute + 1
    if (n?.length > 2 && [s - 1, s + 1].some((v) => n[v] && n[s] && pres(centreDe(...n[s]), centreDe(...n[v]), 8))) zones.value = zones.value.map((z, j) => (j === redim.i ? avecChemin(z, n.filter((_, v) => v !== s)) : z))
    const pts = zones.value[redim.i]?.pts; const k = redim.prise.sommet
    if (pts?.length > 3 && k !== undefined && [k + 1, k - 1].some((v) => pres(centreDe(...pts[k]), centreDe(...pts.at(v % pts.length)), 8))) zones.value = zones.value.map((z, j) => (j === redim.i ? avecContour(z, pts.filter((_, n) => n !== k)) : z))
    redim = null
    return nextTick(vaSaisir)
  }
  if (trace?.id === e.pointerId) {
    const t = trace; trace = null
    if (t.fleche && t.a.x === t.b.x && t.a.y === t.b.y) return dessine() // pas de flèche dans une seule case
    // Clic droit sans glisser sur une zone ou une flèche : simple, l'ouvrir (texte, retrait, redimensionnement) ; double, changer sa couleur.
    // Ailleurs, ou en glissant : nouvelle zone (une seule case si on n'a pas glissé)
    const { sommet, ajoute } = (t.edite && priseSous(t.p)) || {}
    if (sommet !== undefined || ajoute !== undefined) { // clic droit sur une poignée : un angle est retiré, un bord se réduit à son milieu (il reste au moins trois angles)
      if (ouverte.value.fleche) { // un nœud est retiré ; le voisin d'un bout prend sa place
        const l = chemin(ouverte.value)
        if (sommet !== undefined && l.length > 2) remplace(avecChemin(ouverte.value, l.filter((_, k) => k !== sommet)))
        return nextTick(vaSaisir)
      }
      const pts = contour(ouverte.value)
      const n = pts.length
      if (n > 3) remplace(avecContour(ouverte.value, sommet !== undefined ? pts.filter((_, k) => k !== sommet) : pts.map((q, k) => (k === ajoute ? milieu(q, pts[(k + 1) % n]).map(demi) : q)).filter((_, k) => k !== (ajoute + 1) % n)))
      return nextTick(vaSaisir)
    }
    const sur = t.glisse || t.fleche ? -1 : annotationSous(t.p)
    if (t.edite && edition.value && sur !== edition.value.i) valideZone() // ailleurs : la saisie est gardée, et fermée
    if (sur >= 0) {
      if (droitPremier?.i === sur) {
        clearTimeout(droitPremier.minuteur); droitPremier = null
        derniere = teinteSuivante(zones.value[sur].couleur || ZONE)
        zones.value = zones.value.map((z, j) => (j === sur ? { ...z, couleur: derniere } : z))
        return edition.value && nextTick(vaSaisir)
      }
      clearTimeout(droitPremier?.minuteur)
      droitPremier = { i: sur, minuteur: setTimeout(() => { droitPremier = null; ouvreZone(sur, false) }, DOUBLE) }
      return
    }
    if (t.edite) return
    const z = { ...(t.fleche ? { x0: t.a.x, y0: t.a.y, x1: t.b.x, y1: t.b.y, fleche: 1 } : t.pts ? avecContour({}, t.pts) : zoneDe(t.a, t.b)), texte: '', couleur: derniere }
    const i = zones.value.length
    zones.value = [...zones.value, z]
    return ouvreZone(i, true, z)
  }
  const clic = doigts.has(e.pointerId) && depart && !depart.glisse
  if (depart?.z && depart.glisse && edition.value) nextTick(vaSaisir)
  annule(e)
  if (!clic) return
  const p = pos(e)
  const c = cible(ici(...p))
  const second = premier && Math.hypot(p[0] - premier.p[0], p[1] - premier.p[1]) < (e.pointerType === 'mouse' ? 8 : 24)
  clearTimeout(premier?.minuteur)
  premier = null
  if (second) {
    const { x, y } = ici(...p)
    emit('double', c.cases ? { x: Math.round(x), y: Math.round(y) } : c) // dans un tas : la case exacte
  } else {
    // Un simple clic attend de savoir s'il est double : sa fenêtre s'ouvrirait sous le second
    premier = { p, minuteur: setTimeout(() => { premier = null; emit('choisir', c) }, DOUBLE) }
  }
}
function annule (e) {
  if (trace?.id === e.pointerId) { trace = null; dessine() }
  if (redim?.id === e.pointerId) redim = null
  doigts.delete(e.pointerId)
  if (!doigts.size) depart = null
}
// Ce que désigne un point : le tas dessiné là, sinon la case exacte
function cible (p) {
  const a = tas.value.find((a) => Math.hypot(a.x - p.x, a.y - p.y) * pas() <= a.r)
  if (!a) return { x: Math.round(p.x), y: Math.round(p.y) }
  return a.cases.length === 1 ? { x: a.cases[0].x, y: a.cases[0].y } : { x: a.x, y: a.y, cases: a.cases.map((c) => cle(c.x, c.y)), els: a.els }
}
// Bulle : chaque élément (nom, numéro, niveau, N ; la case aussi pour un tas), par catégorie, au plus BULLE_MAX
const BULLE_MAX = 14
const ligne = (e) => [`${e.nom}${e.age ? ` [${e.age}]` : ''} (${e.id})`, niveau(e)].filter(Boolean).join(', ')
function survole (p) {
  const c = cible(ici(...p))
  const els = c.els || props.cases.get(cle(c.x, c.y))?.els || []
  let place = BULLE_MAX
  const gr = groupes(els).map(([k, l]) => { const v = [...l].sort((a, b) => b.n - a.n).slice(0, Math.max(place, 0)); place -= v.length; return [k, v] }).filter(([, l]) => l.length)
  survol.value = { titre: c.els ? `${c.els.length} éléments` : `${c.x} / ${c.y}`, tas: !!c.els, groupes: gr, reste: Math.max(els.length - BULLE_MAX, 0), trous: !c.els && props.trous.get(cle(c.x, c.y)),
    px: borne(p[0] + 14, 0, Math.max(0, taille.value.w - 320)), py: p[1] > taille.value.h / 2 ? p[1] - 8 : p[1] + 18, haut: p[1] > taille.value.h / 2 }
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
watch([() => props.cases, () => props.trous, () => props.choix, () => props.moi, () => props.marques, () => props.trajet, () => props.liens, zones, edition, () => edition.value?.texte, vue, taille, couleurs], dessine)
// L'annotation ouverte est suivie quand son rang change, et fermée si elle n'existe plus
watch(zones, (l, avant) => {
  if (!edition.value) return
  const i = l.indexOf(avant[edition.value.i])
  if (i >= 0 && i !== edition.value.i) edition.value = { ...edition.value, i }
  else if (i < 0 && (l.length < avant.length || !l[edition.value.i])) edition.value = null
})
watch(vue, () => { if (edition.value) ouvreZone(edition.value.i, edition.value.nouvelle) }) // la saisie suit sa zone (texte tapé gardé)

const opacite = (vu) => (vu < 1440 ? 1 : vu < 10080 ? 0.6 : 0.4)

// Trou, puits, geyser : traits rouges montants. Piège : quadrillage orange
function hachure (g, x, y, t, genre) {
  const piege = genre === 'pieges'
  if (t < 9) { // trop petit pour des traits
    const c = Math.max(t, piege ? 6 : 3)
    g.globalAlpha = piege ? 0.8 : 0.35; g.fillStyle = CAT[genre].color; g.fillRect(x + (t - c) / 2, y + (t - c) / 2, c, c); g.globalAlpha = 1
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
  const dedans = (x, y) => x >= x0 && x <= x1 && y >= y0 && y <= y1
  const P = (p) => [X(p.x) + t / 2, Y(p.y) + t / 2]
  g.textAlign = 'center'; g.textBaseline = 'middle'
  g.fillStyle = coul.surface; g.fillRect(0, 0, w, h)

  // Le calque de la carte : quadrillage, entités, diplomatie, portails et trajet
  const fond = () => {
    // Quadrillage, plus marqué toutes les 10 cases et sur les axes
    g.strokeStyle = encre
    for (const [a, b, trait] of [[x0, x1, (v) => { g.moveTo(X(v), 0); g.lineTo(X(v), h) }], [y0, y1, (v) => { g.moveTo(0, Y(v)); g.lineTo(w, Y(v)) }]]) {
      for (const [pasTrait, alpha] of [...(!palier.value ? [[1, 0.08]] : []), [10, !palier.value ? 0.22 : 0.12]]) {
        g.globalAlpha = alpha; g.lineWidth = 1; g.beginPath()
        for (let v = Math.ceil(a / pasTrait) * pasTrait; v <= b; v += pasTrait) trait(v)
        g.stroke()
      }
    }
    g.globalAlpha = 0.06; g.fillStyle = encre
    g.fillRect(X(0), 0, t, h); g.fillRect(0, Y(0), w, t)
    g.globalAlpha = 1

    for (const k of props.trous.keys()) {
      const x = Math.round(k / 10000); const y = k - x * 10000
      if (dedans(x, y)) hachure(g, X(x), Y(y), t, 'danger')
    }
    const visibles = [...props.cases.values()].filter((v) => dedans(v.x, v.y))
    for (const v of visibles) if (v.danger === 'pieges' || (v.danger && !props.trous.has(cle(v.x, v.y)))) hachure(g, X(v.x), Y(v.y), t, v.danger)

    // Fantôme de la couleur de sa catégorie, dans un rond pointillé
    const fantome = (c, cx, cy, m, rond) => {
      g.strokeStyle = CAT[c].color
      if (rond) { g.lineWidth = Math.max(1.2, rond / 14); g.setLineDash([3, 2.5]); g.beginPath(); g.arc(cx, cy, rond, 0, 7); g.stroke(); g.setLineDash([]) }
      g.save()
      g.translate(cx - m / 2, cy - m / 2); g.scale(m / 24, m / 24)
      g.fillStyle = CAT[c].color; g.fill(FORME_FANTOME)
      g.restore()
    }
    // Pastille d'un groupe d'éléments, dans un carré de s pixels ; son nombre va dans le coin d'un carré de b pixels
    const pastille = (c, els, cx, cy, s, b = s) => {
      const alpha = opacite(els.reduce((m, e) => Math.min(m, e.vu ?? 0), Infinity))
      const ic = (c === 'portails' || c === 'portailsCoterie') && els.every(entree) ? icones.entree : icones[c]
      g.fillStyle = CAT[c].color
      if (c.endsWith(FANTOME)) {
        g.globalAlpha = alpha
        if (s < 12) { g.strokeStyle = CAT[c].color; g.lineWidth = 1.2; g.beginPath(); g.arc(cx, cy, Math.max(1.6, s * 0.36), 0, 7); g.stroke() } else fantome(c, cx, cy, s * 0.66, s * 0.46)
        if (els.length > 1 && b >= 18) nombre(c, els.length, cx, cy, s, b)
      } else if (s < 12 || !icone(ic, cx, cy, s * 0.72, () => {
        const sien = c === 'membres' || c.endsWith('Coterie')
        g.beginPath(); g.arc(cx, cy, s * 0.46, 0, 7)
        if (sien && parchemin.value) {   // sur le parchemin, une teinte pleine noie l'icône : fond clair cerclé de la couleur
          g.globalAlpha = alpha
          g.save(); g.fillStyle = '#fffdf5'; g.fill(); g.restore()
          g.strokeStyle = CAT[c].color; g.lineWidth = Math.max(2, s * 0.09); g.stroke()
        } else { g.globalAlpha = (sien ? 0.5 : 0.22) * alpha; g.fill() }
        g.globalAlpha = alpha
      })) {
        g.globalAlpha = alpha
        g.beginPath(); g.arc(cx, cy, Math.max(1.6, s * (els.length > 1 ? 0.46 : 0.36)), 0, 7); g.fill()
      } else if (els.length > 1 && b >= 18) nombre(c, els.length, cx, cy, s, b)
      g.globalAlpha = 1
    }
    const nombre = (c, combien, cx, cy, s, b) => {
      const f = Math.max(9, Math.min(13, s * 0.36))
      g.font = `700 ${f}px 'Inter Variable', sans-serif`
      const l = g.measureText(combien).width + 6
      g.fillStyle = CAT[c].color; g.beginPath(); g.roundRect(cx + b / 2 - l - 1, cy + b / 2 - f - 3, l, f + 3, 4); g.fill()
      g.fillStyle = '#fff'; g.fillText(combien, cx + b / 2 - l / 2 - 1, cy + b / 2 - f / 2 - 1)
    }
    const icone = (ic, cx, cy, m, avant) => {
      if (!ic?.complete || !ic.naturalWidth) return false
      avant?.()
      const r = ic.naturalWidth / ic.naturalHeight
      const iw = r > 1 ? m : m * r; const ih = r > 1 ? m / r : m
      g.drawImage(ic, cx - iw / 2, cy - ih / 2, iw, ih)
      return true
    }

    if (!palier.value) {
      for (const v of visibles) {
        const gr = groupes(v.els).slice(0, 4)
        const [part, places] = PLACES[gr.length]
        gr.forEach(([c, els], i) => pastille(c, els, X(v.x) + t * places[i][0], Y(v.y) + t * places[i][1], t * part, gr.length > 1 ? t * part : t))
      }
    }
    // Un tas : un anneau aux couleurs de ce qu'il contient, l'icône du plus nombreux et le nombre
    for (const a of tas.value) {
      const [cx, cy] = P(a)
      if (cx < -a.r || cy < -a.r || cx > w + a.r || cy > h + a.r) continue
      const total = a.els.length
      if (total === 1) { pastille(a.gr[0][0], a.els, cx, cy, ICONE); continue }
      const trait = Math.max(3.5, a.r * 0.2)
      g.fillStyle = coul.surface; g.beginPath(); g.arc(cx, cy, a.r, 0, 7); g.fill()
      // Chaque couleur garde un arc visible, même pour un seul trõll au milieu de cent monstres
      const parts = a.gr.map(([c, els]) => [c, Math.max(els.length / total, 0.08)])
      const somme = parts.reduce((n, [, p]) => n + p, 0)
      let angle = -Math.PI / 2
      g.lineWidth = trait
      for (const [c, p] of parts) {
        const fin = angle + p / somme * 2 * Math.PI
        g.strokeStyle = CAT[c].color; g.beginPath(); g.arc(cx, cy, a.r - trait / 2, angle, fin); g.stroke()
        angle = fin
      }
      const premierGenre = [...a.gr].sort((p, q) => q[1].length - p[1].length)[0][0]
      const spectre = premierGenre.endsWith(FANTOME)
      const avecIcone = a.r >= 16 && (spectre || icone(icones[premierGenre], cx, cy - a.r * 0.27, 14))
      if (avecIcone && spectre) fantome(premierGenre, cx, cy - a.r * 0.27, 14)
      const f = avecIcone ? Math.max(10, a.r * 0.46) : Math.max(10, a.r * 0.78)
      g.font = `700 ${f}px 'Inter Variable', sans-serif`
      g.fillStyle = encre; g.fillText(total, cx, avecIcone ? cy + a.r * 0.36 : cy + 0.5)
    }

    // Diplomatie : losange pour un ennemi, cercle sinon (pointillé pour « à surveiller »), avec un liseré pour ressortir partout
    const faits = new Set()
    for (const [k, statut] of props.marques) {
      const x = Math.round(k / 10000); const y = k - x * 10000
      const a = tasDe.value.get(k)
      if (!dedans(x, y) || faits.has(a)) continue // une marque par tas, la plus urgente : elles arrivent dans cet ordre
      if (a) faits.add(a)
      const pile = a?.els.length > 1
      const [cx, cy] = pile ? P(a).map((v) => v - a.r * 0.74) : P({ x, y }) // sur un tas, petite marque pleine en haut à gauche
      const r = (pile ? 5 : a ? a.r : Math.max(7, t * 0.48)) * (statut === 'ennemi' ? 1.25 : 1)
      g.beginPath()
      if (statut === 'ennemi') { g.moveTo(cx, cy - r); g.lineTo(cx + r, cy); g.lineTo(cx, cy + r); g.lineTo(cx - r, cy); g.closePath() } else g.arc(cx, cy, r, 0, 7)
      g.strokeStyle = coul.surface; g.lineWidth = 5; g.stroke()
      if (pile) { g.fillStyle = STATUTS[statut]?.color || '#888'; g.fill(); continue }
      g.setLineDash(statut === 'surveille' ? [5, 3] : [])
      g.strokeStyle = STATUTS[statut]?.color || '#888'; g.lineWidth = 2.5; g.stroke(); g.setLineDash([])
    }

    // Portail -> sortie : pointillé violet, flèche vers la sortie
    for (const [x, y, , xd, yd] of props.liens) {
      const [ax, ay, bx, by] = [X(x) + t / 2, Y(y) + t / 2, X(xd) + t / 2, Y(yd) + t / 2]
      g.lineCap = 'round'; g.setLineDash([8, 6])
      for (const [c, l] of [[coul.surface, 6], [PORTAIL, 3]]) { g.strokeStyle = c; g.lineWidth = l; g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by); g.stroke() }
      g.setLineDash([])
      const a = Math.atan2(by - ay, bx - ax); const r = Math.max(6, Math.min(12, t * 0.5)); const px = bx - Math.cos(a) * r * 0.6; const py = by - Math.sin(a) * r * 0.6
      g.fillStyle = PORTAIL; g.strokeStyle = coul.surface; g.lineWidth = 2
      g.beginPath(); g.moveTo(px + Math.cos(a) * r, py + Math.sin(a) * r)
      g.lineTo(px + Math.cos(a + 2.5) * r, py + Math.sin(a + 2.5) * r); g.lineTo(px + Math.cos(a - 2.5) * r, py + Math.sin(a - 2.5) * r); g.closePath(); g.stroke(); g.fill()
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
  }

  // La carte et les annotations, dans l'ordre des calques, puis celle en cours de tracé ; les titres par-dessus tout
  const fleche = (z) => {
    const pts = chemin(z).map((q) => centreDe(...q)); const r = 13; const teinte = z.couleur || ZONE
    const [[ax, ay], [bx, by]] = [pts[0], pts.at(-1)]
    const angle = (p, q) => Math.atan2(q[1] - p[1], q[0] - p[0]) // du bout vers l'extérieur
    const [a0, a] = [angle(pts[1], pts[0]), angle(pts.at(-2), pts.at(-1))]
    const pointe = (x, y, a) => { g.beginPath(); g.moveTo(x, y); g.lineTo(x - Math.cos(a - 0.45) * r, y - Math.sin(a - 0.45) * r); g.lineTo(x - Math.cos(a + 0.45) * r, y - Math.sin(a + 0.45) * r); g.closePath() }
    const pointes = [...(z.fleche & 1 ? [[bx, by, a]] : []), ...(z.fleche & 2 ? [[ax, ay, a0]] : [])]
    const retrait = (bit) => (z.fleche & bit ? r * 0.7 : 0) // le trait s'arrête dans la pointe
    g.globalAlpha = alphaDe(z); g.lineCap = 'round'
    for (const [c, l] of [[coul.surface, 7], [teinte, 3.5]]) {
      g.strokeStyle = g.fillStyle = c; g.lineWidth = l
      g.setLineDash(z.texte === undefined && c === teinte ? [8, 7] : [])
      g.beginPath(); g.moveTo(ax - Math.cos(a0) * retrait(2), ay - Math.sin(a0) * retrait(2)); pts.slice(1, -1).forEach((q) => g.lineTo(...q)); g.lineTo(bx - Math.cos(a) * retrait(1), by - Math.sin(a) * retrait(1)); g.stroke(); g.setLineDash([])
      for (const q of pointes) { pointe(...q); if (c !== teinte) { g.lineWidth = 4; g.stroke() } g.fill() }
    }
    g.globalAlpha = 1
  }
  const enCours = trace && !trace.edite && (trace.fleche ? { x0: trace.a.x, y0: trace.a.y, x1: trace.b.x, y1: trace.b.y, fleche: 1 } : trace.pts ? avecContour({}, trace.pts) : zoneDe(trace.a, trace.b))
  g.save(); g.lineJoin = 'round'
  const annotations = [...zones.value.filter((z) => !z.cache || z === ouverte.value), ...(enCours && (!trace.fleche || trace.a.x !== trace.b.x || trace.a.y !== trace.b.y) ? [enCours] : [])]
  const zone = (z) => {
    const pts = contour(z).map((q) => centreDe(...q))
    g.beginPath(); pts.forEach((q, i) => g[i ? 'lineTo' : 'moveTo'](...q)); g.closePath()
    g.globalAlpha = alphaDe(z); g.fillStyle = g.strokeStyle = z.couleur || ZONE; g.fill()
    g.globalAlpha = 1; g.lineWidth = 2; g.setLineDash(z.texte === undefined ? [6, 4] : []); g.stroke(); g.setLineDash([])
  }
  for (const z of annotations) {
    if (z.carte) { g.restore(); fond(); g.save(); g.lineJoin = 'round' } else if (z.fleche) fleche(z); else zone(z)
  }
  g.textAlign = 'center'; g.textBaseline = 'middle'
  for (const z of annotations) {
    const texte = z === ouverte.value ? edition.value.texte : z.texte // celui de l'annotation ouverte suit la saisie
    if (!texte?.trim()) continue
    const t = titreDe(z, texte)
    g.font = policeTitre(t.f)
    g.strokeStyle = coul.surface; g.lineWidth = Math.max(4, t.f / 5); g.strokeText(texte, t.cx, t.cy); g.fillStyle = z.couleur || ZONE; g.fillText(texte, t.cx, t.cy)
  }
  if (ouverte.value) { // ses poignées, par-dessus tous les calques
    const z = ouverte.value
    const pts = (z.fleche ? chemin(z) : contour(z)).map((q) => centreDe(...q))
    g.fillStyle = coul.surface; g.strokeStyle = z.couleur || ZONE; g.lineWidth = 2
    // Les angles et les bouts (carrés), un angle de plus au milieu d'un bord (ronds)
    if (z.rond) for (const k of [0, 16, 32, 48]) { g.beginPath(); g.arc(...pts[k], 4.5, 0, 7); g.fill(); g.stroke() }
    else for (const [hx, hy] of pts) { g.fillRect(hx - 4, hy - 4, 8, 8); g.strokeRect(hx - 4, hy - 4, 8, 8) }
    if (!z.rond && pts.length < POINTS_MAX) pts.slice(0, z.fleche ? -1 : undefined).forEach((a, i) => { const b = pts[(i + 1) % pts.length]; if (pres(a, b, MILIEU_MIN)) return; g.beginPath(); g.arc(...milieu(a, b), 3.5, 0, 7); g.fill(); g.stroke() })
    const t = edition.value.texte.trim() && titreDe(z, edition.value.texte)
    if (t) { // le titre se tire, son coin rond change sa taille
      g.lineWidth = 1; g.setLineDash([3, 3]); g.strokeRect(t.cx - t.l / 2 - 5, t.cy - t.f / 2 - 5, t.l + 10, t.f + 10); g.setLineDash([])
      g.lineWidth = 2; g.beginPath(); g.arc(...coinTitre(t), 4.5, 0, 7); g.fill(); g.stroke()
    }
  }
  g.restore()

  // Sur un tas, on entoure le tas entier
  if (props.moi && dedans(props.moi.x, props.moi.y)) {
    const a = tasDe.value.get(cle(props.moi.x, props.moi.y))
    g.strokeStyle = coul.primary; g.lineWidth = 3
    g.beginPath(); g.arc(...P(a || props.moi), a ? a.r + 3 : Math.max(8, t * 0.58), 0, 7); g.stroke()
  }
  if (props.choix) {
    const a = tasDe.value.get(props.choix.cases?.[0] ?? cle(props.choix.x, props.choix.y))
    g.strokeStyle = encre; g.lineWidth = 2
    if (a) { g.beginPath(); g.arc(...P(a), a.r + 2, 0, 7); g.stroke() } else if (!props.choix.cases) g.strokeRect(X(props.choix.x) - 1, Y(props.choix.y) - 1, t + 2, t + 2)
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
/** La case est-elle sous les yeux ? Pas hors du cadre, ni dans la colonne que couvre la fenêtre de case (`fenetre`, son cadre à l'écran) */
function voit (x, y, fenetre) {
  const [px, py] = centreDe(x, y)
  const b = boite.value.getBoundingClientRect()
  return px > REGLE + 10 && px < taille.value.w && py > REGLE && py < taille.value.h &&
    !(fenetre && b.left + px >= fenetre.left && b.left + px <= fenetre.right && b.top + py >= fenetre.top)
}
defineExpose({ png, voit, reprend, peutAnnuler, peutRetablir, choisitZone, valideZone, choisie: computed(() => edition.value?.i ?? null) })

const ECOUTES = [['keydown', suppr], ['keydown', historique], ['pointerdown', presse, true], ['pointerup', lache], ['dragend', lache]]
let observe = null
onMounted(() => {
  ECOUTES.forEach((l) => window.addEventListener(...l))
  observe = new ResizeObserver(([e]) => { taille.value = { w: e.contentRect.width, h: e.contentRect.height } })
  observe.observe(boite.value)
})
onBeforeUnmount(() => { ECOUTES.forEach((l) => window.removeEventListener(...l)); clearTimeout(finGeste); clearTimeout(premier?.minuteur); observe?.disconnect(); cancelAnimationFrame(prevu) })
</script>

<style scoped>
.carte { position: relative; overflow: hidden; border: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); border-radius: 14px; background: rgb(var(--v-theme-surface)); }
canvas { display: block; width: 100%; height: 100%; touch-action: none; cursor: grab; }
canvas:active { cursor: grabbing; }
canvas:focus-visible { outline: 2px solid rgb(var(--v-theme-primary)); outline-offset: -2px; }
.bulle .cat { margin-top: 3px; font-weight: 600; opacity: 0.8; }
.bulle .rond { display: inline-block; width: 8px; height: 8px; margin-right: 5px; border-radius: 99px; }
.bulle .el { padding-left: 13px; overflow-wrap: anywhere; }
.bulle .pos { white-space: nowrap; }
.bulle { position: absolute; pointer-events: none; z-index: 2; max-width: 320px; padding: 4px 9px; border-radius: 8px; font-size: 0.78rem; line-height: 1.35; background: rgb(var(--v-theme-surface-variant)); color: rgb(var(--v-theme-on-surface-variant)); }
.note-zone { position: absolute; z-index: 3; display: flex; align-items: center; gap: 4px; flex-wrap: wrap; width: 296px; cursor: move; touch-action: none; padding: 4px; border-radius: 8px; background: rgb(var(--v-theme-surface)); box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25); }
.note-zone .prise { margin: 0 -2px; opacity: 0.55; }
.teinte { display: flex; align-items: center; gap: 8px; flex: 0 0 100%; min-width: 0; font-size: 0.78rem; }
.teinte label { display: flex; align-items: center; gap: 6px; flex: 1; min-width: 0; }
.note-zone .teinte input[type=color] { flex: 0 0 40px; padding: 1px; cursor: pointer; }
.note-zone .teinte input[type=range] { flex: 1; min-width: 0; padding: 0; border: 0; height: 20px; accent-color: rgb(var(--v-theme-primary)); }
.note-zone input { flex: 1; min-width: 0; height: 26px; padding: 0 6px; font-size: 0.82rem; color: inherit; border: thin solid rgba(var(--v-border-color), 0.4); border-radius: 6px; }
.astuce { position: absolute; left: 42px; bottom: 6px; z-index: 1; pointer-events: none; font-size: 0.7rem; opacity: 0.55; }
@media (pointer: coarse) { .astuce { display: none; } }
.zoom { position: absolute; right: 10px; bottom: 10px; display: flex; flex-direction: column; gap: 6px; }
</style>
