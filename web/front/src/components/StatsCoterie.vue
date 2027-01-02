<template>
  <div>
    <CoterieSelect v-if="coterieId !== null" :model-value="coterieId" sans-admin sans-perso class="mb-3 choix" @update:model-value="(c) => router.replace({ query: { ...route.query, c } })" />
    <v-empty-state v-else-if="groups.loaded" :icon="mdiAccountGroup" title="Pas encore de coterie" text="Rejoignez une coterie pour voir qui y fait quoi." />
    <v-alert v-if="error" type="error" variant="tonal" class="mb-4">{{ error }}</v-alert>

    <template v-if="data">
      <v-alert type="info" variant="tonal" density="compact" class="mb-4">
        Chaque membre n'est compté que depuis le début de son partage dans cette coterie : ce qu'il a fait avant ne compte pas.
        {{ data.membres }} membre{{ data.membres > 1 ? 's partagent leurs' : ' partage ses' }} événements<template v-if="periode.gran === 'tout'">, depuis le {{ jourLong(data.periode.debut.slice(0, 10)) }}</template>.
      </v-alert>

      <v-tabs v-model="vue" color="primary" density="comfortable" class="mb-4">
        <v-tab value="styles" :prepend-icon="mdiShape">Styles de jeu</v-tab>
        <v-tab value="membres" :prepend-icon="mdiAccountGroup">Membres</v-tab>
        <v-tab value="palmares" :prepend-icon="mdiTrophy">Palmarès</v-tab>
      </v-tabs>

      <template v-if="vue === 'styles'">
        <StyleCards v-model="style" :styles="data.styles">
          <template #default="{ styleJeu }">
            <template v-if="premier(styleJeu.cle)"><v-icon :icon="mdiCrown" size="14" color="primary" class="mr-1" />{{ premier(styleJeu.cle) }}</template>
          </template>
        </StyleCards>
        <BarList :key="style + liste[0]" :title="choisi.pluriel" :note="liste[3]" :unit="liste[2]" :items="rangees" class="mt-3">
          <template v-if="listes.length > 1" #action>
            <v-select :model-value="liste[0]" :items="listes" item-value="0" item-title="1" density="compact" hide-details class="tri" aria-label="Classement affiché" @update:model-value="(v) => { choix[style] = v }" />
          </template>
          <template #totaux>
            <div class="ensemble"><b>{{ total }}</b> pour toute la coterie</div>
          </template>
        </BarList>
      </template>

      <template v-else-if="vue === 'membres'">
        <div class="text-body-small text-medium-emphasis mb-3"><span class="legende"><v-icon :icon="mdiStar" size="12" /> Spécialité</span> le style où le membre est le mieux placé. Ailleurs, plus la case est colorée, mieux il est placé parmi ceux de la coterie. Touchez un membre pour voir son profil, un style pour trier.</div>
        <v-text-field v-model="cherche" :prepend-inner-icon="mdiMagnify" placeholder="Chercher un membre" density="compact" hide-details clearable class="choix mb-3" aria-label="Chercher un membre" />
        <v-card class="card-outlined">
          <v-data-table
            :headers="colonnes" :items="membres" :search="cherche" :items-per-page="-1" v-model:sort-by="tri" density="comfortable" hover hide-default-footer must-sort
            no-data-text="Aucun membre ne correspond." class="carte-styles" @click:row="(_, { item }) => { ouvert = item }"
          >
            <template v-for="s in STYLES" :key="s.cle" #[`header.${s.cle}`]="{ column, getSortIcon, isSorted }">
              <div class="entete" :title="`${s.nom} : ${s.quoi}`">
                <img :src="image(s.icone)" alt="" width="24" height="24">
                <span>{{ s.nom }}</span>
                <v-icon v-if="isSorted(column)" :icon="getSortIcon(column)" size="14" />
              </div>
            </template>
            <template #[`item.nom`]="{ item }">
              <button type="button" class="membre" @click.stop="ouvert = item">
                <span class="font-weight-medium">{{ item.nom }}</span>
                <span class="text-body-small text-medium-emphasis">{{ item.styles.slice(0, 2).map((s) => s.nom).join(' et ') || 'Aucune activité' }}</span>
              </button>
            </template>
            <template v-for="s in STYLES" :key="s.cle" #[`item.${s.cle}`]="{ item }">
              <div class="case" :class="{ specialite: item.styles[0] === s }" :style="item.styles[0] === s ? null : { background: `rgba(var(--v-theme-primary), ${(0.5 * force(item.profil[s.cle])) / 100})` }" :title="item.profil[s.cle] ? `${item.nom}, ${s.nom} : ${fmt(item.profil[s.cle][0])} ${s.unite}, ${rang(item.profil[s.cle][1])} sur ${item.profil[s.cle][2]}${item.styles[0] === s ? ' (sa spécialité)' : ''}` : ''">
                <v-icon v-if="item.styles[0] === s" :icon="mdiStar" size="12" class="mr-1" />                {{ item[s.cle] ? court(item[s.cle]) : '' }}
              </div>
            </template>
          </v-data-table>
        </v-card>
      </template>

      <div v-else class="duo">
        <BarList v-for="[k, title, unit, note] in PALMARES" :key="k" :title="title" :unit="unit" :note="note" :items="data.classements[k]" :limit="5" />
      </div>
    </template>
    <v-skeleton-loader v-else-if="loading" type="heading, image, article" />

    <v-dialog :model-value="!!ouvert" max-width="560" scrollable @update:model-value="ouvert = null">
      <v-card v-if="ouvert">
        <v-card-title class="d-flex align-center ga-2"><span class="nom-fiche">{{ ouvert.nom }}</span><v-spacer /><v-btn :icon="mdiClose" variant="text" density="comfortable" aria-label="Fermer" @click="ouvert = null" /></v-card-title>
        <v-card-text>
          <StyleRadar :profil="ouvert.profil" />
          <StyleRangs :profil="ouvert.profil" class="mt-4" />
        </v-card-text>
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { mdiAccountGroup, mdiClose, mdiCrown, mdiMagnify, mdiShape, mdiStar, mdiTrophy } from '@mdi/js'
import BarList from './BarList.vue'
import CoterieSelect from './CoterieSelect.vue'
import StyleCards from './StyleCards.vue'
import StyleRadar from './StyleRadar.vue'
import StyleRangs from './StyleRangs.vue'
import { getStatsCoterie } from '../lib/api'
import { groupeEnCours, groups, loadGroups, retient } from '../lib/coteries'
import { image } from '../lib/images'
import { retenu } from '../lib/prefs'
import { fmt, jourLong, rang } from '../lib/stats'
import { force, principaux, STYLES, styleDe } from '../lib/styles'
import { useStats } from '../lib/useStats'

// Classements propres à un style, en plus de son total et de chacune de ses capacités : [clé, nom, unité, explication]
const AUTRES = {
  frappe: [['degats', 'PV enlevés', ' PV', 'PV réellement enlevés, et entre parenthèses les dégâts avant armure.'], ['tues', 'Monstres tués', '', 'Monstres tués.']],
  tank: [['encaisse', 'PV encaissés', ' PV', 'Dégâts encaissés, sans les coups mortels.'], ['miracule', 'Miraculés', '', 'Coups encaissés en restant en vie avec 10 PV ou moins.']],
  esquive: [['style:esquive', 'Tout le style', '', 'Attaques esquivées ou parées, pouvoirs résistés et Bulles Anti-Magie.'], ['danse', 'Taux d\'esquive', ' %', 'Part des attaques esquivées, à partir de 10 attaques reçues.'], ['parees', 'Parades', '', 'Attaques parées (celles déjà esquivées ne comptent pas deux fois).']],
  soin: [['soigne', 'PV soignés', ' PV', 'PV rendus aux autres trõlls avec Sacrifice, potions et parchemins. Estimés pour les potions et parchemins : 2 PV par D3.'], ['sacrifie', 'PV sacrifiés', ' PV', 'PV perdus en lançant Sacrifice.']],
  protege: [['style:protege', 'Toutes les protections', '', 'Interpositions, insultes efficaces et hurlements effrayants.'], ['interpos', 'Interpositions', '', 'Interpositions pour protéger un autre trõll.'], ['insultes', 'Insultes', '', 'Insultes efficaces : la cible s\'en prend à celui qui l\'insulte.']],
  support: [['style:support', 'Tout le style', '', 'Potions et parchemins utilisés, lancers de potions, mélanges, painthures, réparations, bidouilles, grattages, concassages, écriture magique et champignons plantés.'], ['objets', 'Potions et parchemins', '', 'Potions et parchemins utilisés, hors lancers de potions.']],
  pille: [['style:pille', 'Tout le style', '', 'Ramassages et identifications de trésors, identifications de champignons, télékinésie.'], ['ramasses', 'Ramassages', '', 'Ramassages de trésors, quel que soit le nombre de trésors pris en une fois.']],
  envoute: [
    ['style:envoute', 'Tous les malus', '', 'Sortilèges et compétences qui affaiblissent la cible, en nombre d\'utilisations.'],
    ['esq', 'Hypnotisme : esquive', ' D6', 'Dés d\'esquive retirés.'], ['arm', 'Fracassage : armure', ' D3', 'Dés d\'armure retirés.'], ['reg', 'Rafale psychique : régénération', '', 'Points de régénération retirés.'],
    ['deg', 'Faiblesse passagère : dégâts', '', 'Points de dégâts retirés.'], ['att', 'Siphon des âmes : attaque', '', 'Points d\'attaque retirés par la nécrose.'], ['vue', 'Vue troublée : vue', '', 'Cases de vue retirées.'],
    ['flash', 'Flash aveuglant : attaque, esquive, vue', '', 'Points retirés à l\'attaque, à l\'esquive et à la vue.'], ['tour', 'Paralysie : durée du tour', ' D3 min', 'Dés de minutes ajoutés au tour.'],
  ],
}
const PALMARES = [
  ['capas', 'Spécialistes', '', 'Pour chaque compétence et sortilège, le membre qui l\'utilise le plus.'],
  ['px', 'PX gagnés', ' PX', ''],
  ['mm', 'Gains de MM', '', 'Points de Maîtrise Magique gagnés.'],
  ['rm', 'Gains de RM', '', 'Points de Résistance Magique gagnés.'],
  ['gaffe', 'Gaffeurs', ' PV', 'PV retirés aux membres de la coterie (explosions, pièges, potions). Estimés pour les potions et parchemins.'],
  ['pv1', 'Rois de la pichenette', '', 'Frappes qui n\'ont fait perdre que 1 PV.'],
  ['morts', 'Cimetière', '', 'Décès.'],
]

const props = defineProps({ periode: { type: Object, required: true } })
const route = useRoute()
const router = useRouter()
const vue = retenu('stats.coterie.partie', 'styles', { valide: (p) => ['styles', 'membres', 'palmares'].includes(p) })
const style = retenu('stats.style', 'soin', { valide: styleDe })
const choix = retenu('stats.classements', {}, { valide: (c) => c && typeof c === 'object' })   // classement choisi dans chaque style
const cherche = retenu('stats.membre', '', { onglet: true })
const tri = retenu('stats.tri', [{ key: 'nom', order: 'asc' }], { valide: (t) => Array.isArray(t) && t.length === 1 && (t[0].key === 'nom' || styleDe(t[0].key)) })
const ouvert = ref(null)
const coterieId = computed(() => groups.coteries.find((c) => c.id === Number(route.query.c))?.id ?? groupeEnCours.value)
watch([() => route.query.c, () => groups.loaded], ([c]) => { if (route.name === 'stats' && c !== undefined) retient(Number(c)) }, { immediate: true })
onMounted(() => { loadGroups().catch((e) => { error.value = e.message }) })
const { data, loading, error } = useStats(async () => (coterieId.value === null ? null : getStatsCoterie(coterieId.value, props.periode)), [() => props.periode, coterieId])

const choisi = computed(() => styleDe(style.value))
const listes = computed(() => [
  ...(AUTRES[style.value] || [['style:' + style.value, 'Tout le style', '', choisi.value.quoi + '.']]),
  ...data.value.styles[style.value].capas.map((c) => ['capa:' + c.nom, c.nom, '', `Utilisations de « ${c.nom} ».`]),
])
const liste = computed(() => listes.value.find((l) => l[0] === choix.value[style.value]) || listes.value[0])
const total = computed(() => {
  const t = data.value.totaux
  if (liste.value[0] === 'danse') return (t.def ? Math.round((100 * t.def_esq) / t.def) : 0) + ' %'
  return fmt((data.value.classements[liste.value[0]] || []).reduce((s, x) => s + x.n, 0)) + liste.value[2]
})
// Détail d'un membre au survol : tout ce que le style additionne, et ses autres classements
const ATTAQUES = ['Projectile Magique', 'Vampirisme', 'Coup de Butoir', 'Botte Secrète', 'Griffe du Sorcier', 'Explosion', 'Projection', 'Frénésie', 'Attaque Précise', 'RotoBaffe', 'Balayage', 'Contre-Attaquer', 'Roulade', 'Abordement']
const DETAIL = { esquive: [['def_esq', 'Attaques esquivées', ''], ['pouv_resi', 'Pouvoirs résistés', '']], frappe: ATTAQUES.map((c) => ['capa:' + c, c, ' fois']), soin: [['capa:Sacrifice', 'Sacrifice', ' fois']] }
const detail = computed(() => [
  ...(DETAIL[style.value] || []),
  ...listes.value.filter((l) => !l[0].startsWith('style:')).map((l) => [l[0], l[1], l[0].startsWith('capa:') ? ' fois' : l[2]]),
].map(([k, nom, unite]) => [nom, unite, new Map((data.value.classements[k] || []).map((x) => [x.nom, x.n]))]))
const rangees = computed(() => (data.value.classements[liste.value[0]] || []).map((x) => ({ ...x, lignes: detail.value.filter((d) => d[2].get(x.nom)).map(([nom, unite, n]) => [nom, fmt(n.get(x.nom)) + unite]) })))
const premier = (cle) => data.value.classements['style:' + cle]?.[0]?.nom

const membres = computed(() => data.value.profils.map((m) => ({
  nom: m.nom, profil: m.styles, styles: principaux(m.styles), ...Object.fromEntries(STYLES.map((s) => [s.cle, m.styles[s.cle]?.[0] || 0])),
})))
const alpha = (a, b) => a.localeCompare(b, 'fr', { sensitivity: 'base' })
const colonnes = [{ key: 'nom', title: 'Membre', fixed: true, minWidth: 150, sort: alpha }, ...STYLES.map((s) => ({ key: s.cle, title: s.nom, align: 'center', minWidth: 62, filterable: false }))]
const court = (n) => n.toLocaleString('fr-FR', { notation: 'compact', maximumFractionDigits: n < 10000 ? 1 : 0 })
</script>

<style scoped>
.choix { max-width: 420px; }
.tri { flex: 0 1 300px; }
.nom-fiche { white-space: normal; line-height: 1.25; overflow-wrap: anywhere; }
.ensemble { margin-bottom: 8px; } .ensemble b { font-size: 1.15rem; }
.entete { display: inline-flex; flex-direction: column; align-items: center; gap: 2px; font-size: 0.68rem; padding: 6px 0; }
.membre { border: 0; background: none; cursor: pointer; display: flex; flex-direction: column; padding: 4px 0; text-align: left; line-height: 1.25; overflow-wrap: anywhere; }
.case { min-height: 34px; display: flex; align-items: center; justify-content: center; border-radius: 6px; font-size: 0.8rem; font-variant-numeric: tabular-nums; white-space: nowrap; }
.specialite { background: rgb(var(--v-theme-warning)); color: rgb(var(--v-theme-on-warning)); font-weight: 700; }
.legende { display: inline-flex; align-items: center; gap: 3px; padding: 0 7px; border-radius: 5px; font-weight: 700; background: rgb(var(--v-theme-warning)); color: rgb(var(--v-theme-on-warning)); }
.carte-styles :deep(td) { padding: 0 2px !important; cursor: pointer; }
.carte-styles :deep(th) { padding: 0 2px !important; }
.carte-styles :deep(td:first-child), .carte-styles :deep(th:first-child) { padding-left: 14px !important; }
</style>
