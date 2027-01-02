<template>
  <div class="page trollarium">
    <div class="barre">
      <v-btn v-if="route.query.t" variant="text" size="small" :prepend-icon="mdiArrowLeft" @click="router.push({ query: { c: coterieId } })">Recherche</v-btn>
      <h1 v-else class="page-title d-none d-md-block mr-2">Trollarium</h1>
      <CoterieSelect :model-value="coterieId" class="flex-0-0" @update:model-value="(c) => router.push({ query: { c } })" />
      <v-autocomplete
        v-model="selected"
        v-model:search="query"
        :items="results"
        :item-title="(t) => `${t.nom} (${t.id})`"
        return-object
        no-filter
        clearable
        density="comfortable"
        :loading="searching"
        :prepend-inner-icon="mdiMagnify"
        placeholder="Nom ou numéro du trõll"
        :no-data-text="query && query.length > 1 ? 'Aucun trõll trouvé' : 'Tapez un nom ou un numéro'"
        hide-details
        aria-label="Rechercher un trõll"
        :menu-props="{ maxHeight: 380 }"
      >
        <template #item="{ props: itemProps, item }">
          <v-list-item v-bind="itemProps" :title="`${item.nom} (${item.id})`" :subtitle="[item.race, item.niv && 'niveau ' + item.niv].filter(Boolean).join(', ')" />
        </template>
      </v-autocomplete>
    </div>

    <!-- Recherche : raccourcis de la coterie choisie -->
    <template v-if="!route.query.t">
      <div v-if="!raccourcis" class="mt-4"><v-skeleton-loader type="list-item@3" class="rounded-lg" /></div>
      <template v-else>
        <div v-if="coterieId === 0" class="text-body-medium text-medium-emphasis mt-4">Toutes les coteries : cherchez un trõll, sa fiche réunit ce que SCIZ sait de plus récent.</div>
        <section v-else class="bloc mt-4">
          <h2>Membres <span class="compte">{{ raccourcis.membres.length }}</span></h2>
          <div class="puces">
            <router-link v-for="t in raccourcis.membres" :key="t.id" class="puce" :to="{ query: { c: coterieId, t: t.id } }">{{ t.nom }}</router-link>
          </div>
        </section>
        <section v-for="s in raccourcis.statuts.filter((s) => ennemis?.some((e) => e.statut === s.cle))" :key="s.cle" class="bloc mt-3">
          <h2><span class="pastille" :style="{ background: s.couleur }" />{{ s.label }} <span class="compte">{{ ennemis.filter((e) => e.statut === s.cle).length }}</span></h2>
          <div class="puces">
            <router-link v-for="t in ennemis.filter((e) => e.statut === s.cle)" :key="t.id" class="puce ennemie" :style="{ '--c': s.couleur }" :to="{ query: { c: coterieId, t: t.id } }">{{ t.nom }}</router-link>
          </div>
        </section>
        <v-skeleton-loader v-if="raccourcis.statuts.length && !ennemis" type="list-item" class="rounded-lg mt-3" aria-label="Trõlls ennemis en cours de chargement" />
        <div v-else-if="raccourcis.statuts.length && !ennemis.length" class="text-body-small text-medium-emphasis mt-3">La coterie ne sait rien des trõlls de ses catégories ennemies.</div>
      </template>
    </template>

    <div v-else-if="loading" class="mt-4"><v-skeleton-loader type="article, table-row-divider@4" class="rounded-lg" /></div>
    <v-alert v-else-if="erreur" type="info" variant="tonal" density="compact" class="mt-4">{{ erreur }}</v-alert>

    <!-- Fiche -->
    <template v-else-if="r">
      <div class="tete mt-3">
        <TrollAvatar :src="r.troll.blason" :name="r.troll.nom" :seed="r.troll.nom" :size="44" />
        <div class="min-w-0">
          <div class="nom">
            <a :href="`https://games.mountyhall.com/mountyhall/View/PJView.php?ai_IDPJ=${r.troll.id}`" target="_blank" rel="noopener">{{ r.troll.nom }}</a>
            <span class="text-medium-emphasis font-weight-regular"> ({{ r.troll.id }})</span>
          </div>
          <div class="sous">{{ [r.troll.race, r.troll.niv && 'niveau ' + r.troll.niv, r.troll.guilde_id && `guilde ${r.troll.guilde || 'inconnue'} (${r.troll.guilde_id})`].filter(Boolean).join(', ') }}</div>
        </div>
        <div class="sources">
          <div v-if="r.sources.sp4">Profil du {{ date(r.sources.sp4) }}</div>
          <div v-if="r.sources.aa">AA de {{ r.sources.aa[1] }}, le {{ date(r.sources.aa[0]) }}</div>
          <div v-if="r.sources.vu">Vu par {{ r.sources.vu[1] }} le {{ date(r.sources.vu[0]) }}</div>
          <div v-if="!r.profil">Ne partage pas son profil avec la coterie</div>
        </div>
      </div>

      <div class="grille mt-3">
        <section v-if="etat.length" class="bloc">
          <h2>État</h2>
          <table class="kv">
            <tr v-for="e in etat" :key="e[0]"><th>{{ e[0] }}</th><td>
              <span v-if="e[0] === 'Vie' && vie" class="vie"><span :style="{ width: vie.pct + '%', background: vie.couleur }" /></span>{{ e[1] }}
            </td></tr>
          </table>
        </section>
        <section v-if="tour.length" class="bloc">
          <h2>Tour de jeu</h2>
          <table class="kv">
            <tr v-for="e in tour" :key="e[0]" :class="{ fort: e[2] }"><th>{{ e[0] }}</th><td>{{ e[1] }}</td></tr>
          </table>
        </section>

        <section v-if="caracs.length" class="bloc large">
          <h2>Caractéristiques</h2>
          <div class="defile"><table class="tab serre">
            <thead><tr><th>Nom</th><th>Base</th><th>Physique</th><th>Magique</th><th>Moyenne</th></tr></thead>
            <tbody>
              <tr v-for="c in caracs" :key="c.lib"><th>{{ c.lib }}</th><td>{{ c.base }}</td><td>{{ c.phy }}</td><td>{{ c.mag }}</td><td class="fort">{{ c.moy }}</td></tr>
            </tbody>
          </table></div>
          <div v-if="deduites.length" class="pied">
            <span v-for="d in deduites" :key="d[0]">{{ d[0] }} : <strong>{{ d[1] }}</strong></span>
          </div>
          <div v-if="r.sources.depuis_aa.length" class="pied text-medium-emphasis">D'après l'analyse anatomique : {{ r.sources.depuis_aa.join(', ') }}.</div>
        </section>

        <section v-if="r.jets.length" class="bloc large">
          <h2>Jets observés <span class="compte">{{ r.jets.length }}</span></h2>
          <div class="defile"><table class="tab jets">
            <thead><tr><th>Date</th><th></th><th>Action</th><th>Contre</th><th v-for="c in colonnesJets" :key="c.k" :title="c.titre">{{ c.l }}</th><th></th></tr></thead>
            <tbody>
              <tr v-for="j in r.jets" :key="j.event_id">
                <td class="nowrap"><router-link :to="{ path: '/voliere', query: { c: coterieId, numero: r.troll.id, avant: wallMs(j.time) } }" title="Voir l'événement dans la Volière">{{ dateCourte(j.time) }}</router-link></td>
                <td><v-icon :icon="j.attaque ? mdiSword : mdiShieldHalfFull" size="16" :color="j.attaque ? 'error' : 'info'" :title="j.attaque ? 'Il attaque' : 'Il se défend'" /></td>
                <td>{{ j.type }}</td><td>{{ j.autre }}</td>
                <td v-for="c in colonnesJets" :key="c.k"><span v-if="def(c.v(j))" :class="{ sien: c.sien === (j.attaque ? 'att' : 'def') }">{{ c.v(j) }}</span></td>
                <td><v-btn :icon="mdiEmailOutline" size="x-small" variant="text" density="comfortable" title="Voir le mail" @click="ouvreMail(j)" /></td>
              </tr>
            </tbody>
          </table></div>
        </section>

        <section v-for="g in capacites" :key="g.type" class="bloc large">
          <h2>{{ g.type }} <span class="compte">{{ g.liste.length }}</span></h2>
          <table class="tab">
            <thead><tr><th>Nom</th><th>Niveaux</th><th>Effet</th></tr></thead>
            <tbody>
              <tr v-for="c in g.liste" :key="c.nom">
                <th>{{ c.nom }}</th>
                <td>{{ c.niveaux }}</td>
                <td class="text-medium-emphasis">{{ c.values }}</td>
              </tr>
            </tbody>
          </table>
        </section>

        <template v-if="r.profil">
          <section class="bloc large">
            <h2>Équipement porté <span class="compte">{{ r.equipement.length }}</span></h2>
            <div v-if="!r.equipement.length" class="pied text-medium-emphasis">Pas encore relevé (scripts statiques).</div>
            <template v-else>
              <div class="pied haut">
                <span>Effet total : <strong>{{ total(r.equipement.map((o) => o.effet)) || 'aucun' }}</strong></span>
                <span>Poids : <strong>{{ Math.floor(r.equipement.reduce((n, o) => n + (+o.poids || 0), 0)) }} min</strong></span>
                <span v-if="def(f.gg)">Bourse : <strong>{{ f.gg }} GG'</strong></span>
              </div>
              <div class="poupee">
                <div v-for="(cote, i) in [ZONES_G, null, ZONES_D]" :key="i" :class="cote ? 'cote' : 'centre'">
                  <svg v-if="!cote" viewBox="0 0 309 384" class="troll" role="img" aria-label="Emplacements d'équipement du trõll">
                    <mask id="corps" style="mask-type: alpha"><image :href="corps" width="309" height="384" /></mask>
                    <image :href="corps" width="309" height="384" />
                    <g mask="url(#corps)">
                    <g v-for="p in PARTIES" :key="p.cle" :class="['part', { porte: parZone[p.cle]?.length, actif: survol === p.cle }]" @mouseenter="survol = p.cle" @mouseleave="survol = null">
                      <path v-for="(d, n) in p.d" :key="n" :d="d" />
                    </g>
                    </g>
                  </svg>
                  <div v-for="z in cote || []" :key="z.cle" class="zone" :class="{ vide: !parZone[z.cle].length, actif: survol === z.cle }" @mouseenter="survol = z.cle" @mouseleave="survol = null">
                    <div class="lib">{{ z.lib }}</div>
                    <div v-for="o in parZone[z.cle]" :key="o.id" class="objet">
                      <strong>{{ o.nom }}</strong> {{ o.templates }}
                      <div v-if="effets(o.effet)" class="effet">{{ effets(o.effet) }}</div>
                    </div>
                    <div v-if="!parZone[z.cle].length" class="effet">vide</div>
                  </div>
                </div>
              </div>
            </template>
          </section>

          <section class="bloc">
            <h2>Mouches <span class="compte">{{ presentes.length }}<template v-if="presentes.length !== r.mouches.length">/{{ r.mouches.length }}</template></span></h2>
            <div v-if="!r.mouches.length" class="pied text-medium-emphasis">Pas encore relevées (scripts statiques).</div>
            <template v-else>
              <div class="pied haut"><span>Effet total : <strong>{{ total(presentes.map((m) => MOUCHE[m.type])) || 'aucun' }}</strong></span></div>
              <table class="tab">
                <thead><tr><th>Type</th><th>Effet</th><th>Nombre</th></tr></thead>
                <tbody>
                  <tr v-for="g in mouchesParType" :key="g.type"><th>{{ g.type }}</th><td>{{ MOUCHE[g.type] || '' }}</td><td>{{ g.n }}<span v-if="g.absentes" class="text-medium-emphasis"> (+{{ g.absentes }} absente{{ g.absentes > 1 ? 's' : '' }})</span></td></tr>
                </tbody>
              </table>
              <details class="pied">
                <summary>Toutes les mouches</summary>
                <table class="tab">
                  <thead><tr><th>Réf.</th><th>Nom</th><th>Type</th><th>Âge</th></tr></thead>
                  <tbody>
                    <tr v-for="m in r.mouches" :key="m.id" :class="{ absente: m.presence && m.presence !== 'LA' }"><td>{{ m.id }}</td><td>{{ m.nom }}</td><td>{{ m.type }}</td><td>{{ m.age }}</td></tr>
                  </tbody>
                </table>
              </details>
            </template>
          </section>

          <section class="bloc">
            <h2>Suivants <span class="compte">{{ r.suivants.length }}</span></h2>
            <div v-if="!r.suivants.length" class="pied text-medium-emphasis">Aucun suivant connu.</div>
            <table v-else class="tab">
              <thead><tr><th>Suivant</th><th>Position</th><th>Vu le</th></tr></thead>
              <tbody>
                <tr v-for="s in r.suivants" :key="s.id"><th>{{ s.nom }} <span class="text-medium-emphasis font-weight-regular">({{ s.id }})</span></th>
                  <td class="nowrap">{{ def(s.pos_x) ? `${s.pos_x} / ${s.pos_y} / ${s.pos_n}` : '' }}</td><td class="nowrap">{{ s.vu ? date(s.vu) : '' }}</td></tr>
              </tbody>
            </table>
          </section>
        </template>
      </div>
    </template>
  </div>
  <v-dialog :model-value="!!mail" max-width="760" scrollable @update:model-value="mail = null">
    <v-card v-if="mail" class="card-outlined">
      <v-card-title class="d-flex align-center ga-2 pt-4"><v-icon :icon="mdiEmailOutline" /><span class="text-wrap">{{ mail.sujet || 'Mail d\'origine' }}</span></v-card-title>
      <v-card-subtitle>{{ date(mail.time) }} | {{ mail.owner_nom }}</v-card-subtitle>
      <v-divider class="mt-3" />
      <v-card-text><div class="mono pre-wrap">{{ mail.texte || 'Contenu indisponible.' }}</div></v-card-text>
      <v-divider />
      <v-card-actions><v-spacer /><v-btn color="primary" variant="tonal" @click="mail = null">Fermer</v-btn></v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup>
// Trollarium : choix d'une coterie, puis d'un trõll, et sa fiche avec tout ce que la coterie en sait (mise en forme de MountyHall)
import { computed, ref, watch } from 'vue'
import corps from '../assets/images/equipement.webp'
import { useRoute, useRouter } from 'vue-router'
import { mdiArrowLeft, mdiEmailOutline, mdiMagnify, mdiShieldHalfFull, mdiSword } from '@mdi/js'
import CoterieSelect from '../components/CoterieSelect.vue'
import TrollAvatar from '../components/TrollAvatar.vue'
import { getTrollarium, getTrollariumEnnemis, getTrollariumMail, getTrollariumRaccourcis, searchTrollarium } from '../lib/api'
import { allMemberCoteries, groups, loadGroups, retient } from '../lib/coteries'
import { prefs } from '../lib/prefs'
import { formatDateTime, wallMs } from '../lib/time'

const route = useRoute()
const router = useRouter()
const query = ref('')
const results = ref([])
const searching = ref(false)
const selected = ref(null)
const r = ref(null)
const loading = ref(false)
const erreur = ref('')
const survol = ref(null)

loadGroups().catch(() => {})
// Coterie : celle de l'adresse, sinon la coterie en cours, sinon la première (0 : toutes, pour l'administrateur)
const coterieId = computed(() => {
  const c = route.query.c !== undefined ? Number(route.query.c) : prefs.coterieId
  return allMemberCoteries().some((x) => x.id === c) ? c : groups.coteries[0]?.id ?? groups.perso?.id ?? null
})
watch([() => route.query.c, () => groups.loaded], ([c]) => { if (route.name === 'trollarium' && c !== undefined) retient(Number(c)) }, { immediate: true })

let timer = null
let seq = 0
watch(query, (q) => {
  clearTimeout(timer)
  if (!q || q.length < 2 || (selected.value && q === `${selected.value.nom} (${selected.value.id})`)) return
  timer = setTimeout(async () => {
    const n = ++seq
    searching.value = true
    try { const l = await searchTrollarium(q); if (n === seq) results.value = l } catch { /* recherche suivante */ } finally { if (n === seq) searching.value = false }
  }, 250)
})
watch(selected, (t) => { if (t && Number(route.query.t) !== t.id) router.push({ query: { c: coterieId.value, t: t.id } }) })

// Raccourcis de la coterie choisie ; la fiche d'un trõll, vue par cette coterie
const raccourcis = ref(null)
const ennemis = ref(null)   // à part : plus longs à lire que les membres
let seqR = 0
watch(coterieId, async (c) => {
  const n = ++seqR
  raccourcis.value = ennemis.value = null
  if (c === null) return
  getTrollariumEnnemis(c).catch(() => []).then((l) => { if (n === seqR) ennemis.value = l })
  try { const l = await getTrollariumRaccourcis(c); if (n === seqR) raccourcis.value = l } catch { if (n === seqR) raccourcis.value = { membres: [], statuts: [] } }
}, { immediate: true })
let seqF = 0
watch(() => [coterieId.value, Number(route.query.t) || null], async ([c, t]) => {
  const n = ++seqF
  if (!t) { selected.value = null; r.value = null; erreur.value = ''; return }
  if (c === null) return
  loading.value = true
  erreur.value = ''
  try { const x = await getTrollarium(c, t); if (n === seqF) r.value = x } catch (e) { if (n === seqF) { r.value = null; erreur.value = e.message } } finally { if (n === seqF) loading.value = false }
}, { immediate: true })

const date = (s) => formatDateTime(wallMs(s))
const dateCourte = (s) => { const d = date(s); return d.slice(0, 5) + d.slice(10, 16) }   // « 22/12 04:21 »
const signe = (v) => (!v ? '' : v > 0 ? '+' + v : String(v))
const def = (v) => v !== null && v !== undefined

// Jets observés : une colonne par jet présent au moins une fois ; « sien » : le jet du trõll de la fiche, selon qu'il attaque ou se défend
const JETS = [
  { k: 'att', l: 'ATT', titre: 'Attaque', sien: 'att' },
  { k: 'esq', l: 'ESQ', titre: 'Esquive', sien: 'def' },
  { k: 'par', l: 'PAR', titre: 'Parade', sien: 'def' },
  { k: 'ref', l: 'REF', titre: 'Réflexe', sien: 'def' },
  { k: 'deg', l: 'DEG', titre: 'Dégâts', sien: 'att' },
  { k: 'arm', l: 'ARM', titre: 'Armure (dégâts moins PV perdus)', sien: 'def', v: (j) => def(j.deg) && def(j.pdv) && j.deg >= j.pdv ? j.deg - j.pdv : null },
  { k: 'pdv', l: 'PV', titre: 'PV perdus', v: (j) => def(j.pdv) ? -j.pdv : null },
  { k: 'vie', l: 'Vie', titre: 'PV restants' },
  { k: 'soin', l: 'Soin', titre: 'PV soignés', sien: 'att' },
  { k: 'sr', l: 'SR', titre: 'Seuil de résistance' },
  { k: 'resi', l: 'RES', titre: 'Résistance', sien: 'def' },
  { k: 'destab', l: 'DESTAB', titre: 'Déstabilisation', sien: 'att' },
  { k: 'stab', l: 'STAB', titre: 'Stabilité', sien: 'def' },
].map((c) => ({ v: (j) => j[c.k], ...c }))
const colonnesJets = computed(() => JETS.filter((c) => r.value?.jets.some((j) => def(c.v(j)))))

const mail = ref(null)
async function ouvreMail (j) {
  try { mail.value = await getTrollariumMail(coterieId.value, j.event_id) } catch (e) { mail.value = { sujet: 'Mail indisponible', texte: e.message, time: j.time } }
}
const f = computed(() => r.value?.fiche || {})
const pl = (lo, hi, unite = '') => (!def(lo) && !def(hi) ? null : lo === hi || !def(hi) ? `${lo}${unite}` : !def(lo) ? `≤ ${hi}${unite}` : `${lo} à ${hi}${unite}`)
const exact = (k) => def(f.value[`base_${k}_min`]) && f.value[`base_${k}_min`] === f.value[`base_${k}_max`]
const pvMax = computed(() => (exact('pdv') ? f.value.base_pdv_min + (f.value.bonus_pdv_phy || 0) + (f.value.bonus_pdv_mag || 0) : null))

const vie = computed(() => {
  const x = f.value
  const pct = def(x.pdv) && pvMax.value ? Math.min(100, Math.round(100 * x.pdv / pvMax.value)) : def(x.blessure) ? 100 - x.blessure : null
  return pct === null ? null : { pct, couleur: pct > 60 ? 'rgb(var(--v-theme-success))' : pct > 30 ? 'rgb(var(--v-theme-warning))' : 'rgb(var(--v-theme-error))' }
})
const etat = computed(() => {
  const x = f.value
  const statuts = [
    x.camouflage && 'Camouflé', x.invisible && 'Invisible', x.immobile && 'Englué', x.terre && 'À terre', x.course && 'En course', x.levite && 'En lévitation',
    x.nb_parade_prog && `${x.nb_parade_prog} parade(s) programmée(s)`, x.nb_ctr_att_prog && `${x.nb_ctr_att_prog} contre-attaque(s) programmée(s)`,
    x.nb_retraite_prog && `${x.nb_retraite_prog} retraite(s) programmée(s)`, x.malus_arm && `${x.malus_arm} attaque(s) subie(s) ce tour`,
  ].filter(Boolean)
  return [
    ['Position', def(x.pos_x) ? `X = ${x.pos_x} | Y = ${x.pos_y} | N = ${x.pos_n}` : null],
    ['Vie', def(x.pdv) ? `${x.pdv}${pvMax.value ? '/' + pvMax.value : ''} PV` : def(x.blessure) ? `blessé à ${x.blessure} %` : null],
    ['État(s)', statuts.length ? statuts.join(', ') : null],
    ['Concentration', def(x.base_concentration) ? `${x.base_concentration} %` : null],
    ['Fatigue', x.fatigue],
    ['PI', def(x.pi) ? `${x.pi_disp ?? 0} utilisables, ${x.pi} au total` : null],
  ].filter((e) => def(e[1]))
})

// [libellé, clé, faces du dé (0 : pas de dé)] ; moyenne d'un dé : 3,5 pour un D6, 2 pour un D3 (vérifié sur le profil MountyHall)
const CARACS = [['Attaque', 'att', 6], ['Esquive', 'esq', 6], ['Dégâts', 'deg', 3], ['Points de vie', 'pdv', 0], ['Régénération', 'reg', 3],
  ['Armure', 'arm', 3], ['Vue', 'vue', 0], ['Résistance à la magie', 'rm', 0], ['Maîtrise de la magie', 'mm', 0]]
const MOY = { 6: 3.5, 3: 2 }
const caracs = computed(() => {
  const x = f.value
  return CARACS.map(([lib, k, d]) => {
    const lo = x[`base_${k}_min`]; const phy = x[`bonus_${k}_phy`] || 0; const mag = x[`bonus_${k}_mag`] || 0
    const ok = exact(k)
    const pct = (v) => (v && ok && lo && (k === 'rm' || k === 'mm') ? `${signe(Math.round(v * 100 / lo))} %` : signe(v))
    let moy = ok ? (d ? lo * MOY[d] : lo) + phy + mag : null
    if (moy !== null && k === 'deg') moy = `${moy}/${(lo + Math.floor(lo / 2)) * MOY[d] + phy + mag}`   // normal / critique
    return { lib, base: pl(lo, x[`base_${k}_max`], d ? ' D' + d : ''), phy: pct(phy), mag: pct(mag), moy }
  }).filter((c) => c.base !== null || c.phy || c.mag)
})
// Caractéristiques déduites (Mountypedia) : Corpulence = D d'armure + PV/10, Agilité = D d'esquive + D de régénération,
// Réflexe/Stabilité = 2/3 de l'agilité en D6, avec les bonus d'esquive
const deduites = computed(() => {
  const x = f.value
  const out = []
  if (exact('arm') && exact('pdv')) out.push(['Corpulence', `${x.base_arm_min + Math.floor(x.base_pdv_min / 10)} points`])
  if (exact('esq') && exact('reg')) {
    const agi = x.base_esq_min + x.base_reg_min; const de = Math.floor(agi * 2 / 3)
    const bm = [x.bonus_esq_phy || 0, x.bonus_esq_mag || 0]
    out.push(['Agilité', `${agi} points`], ['Réflexe/Stabilité', `${de} D6 ${bm.map((v) => (v < 0 ? v : '+' + v)).join('\\')} (moyenne ${de * 3.5 + bm[0] + bm[1]})`])
  }
  return out
})

const presentes = computed(() => (r.value?.mouches || []).filter((m) => !m.presence || m.presence === 'LA'))
const mouchesParType = computed(() => {
  const m = new Map()
  for (const x of r.value?.mouches || []) {
    const g = m.get(x.type) || { type: x.type, n: 0, absentes: 0 }
    if (!x.presence || x.presence === 'LA') g.n++; else g.absentes++
    m.set(x.type, g)
  }
  return [...m.values()].sort((a, b) => b.n - a.n || a.type.localeCompare(b.type))
})
const duree = (m) => (!def(m) ? null : `${m < 0 ? '- ' : ''}${Math.floor(Math.abs(m) / 60)} h ${String(Math.abs(m) % 60).padStart(2, '0')}`)
const plus = (m) => (m > 0 ? '+ ' + duree(m) : duree(m))
const tour = computed(() => {
  const x = f.value
  const out = [
    ['Date limite d\'action', x.next_dla ? date(x.next_dla) : null, true],
    ['PA restants', def(x.pa) ? `${x.pa} PA` : null],
  ]
  if (def(x.base_tour_min)) {
    const bonus = (x.bonus_tour_phy || 0) + (x.bonus_tour_mag || 0)
    const mouches = r.value.profil && r.value.mouches.length ? -20 * presentes.value.filter((m) => m.type === 'Rivatant').length : null
    const blessures = def(x.pdv) && pvMax.value ? Math.max(0, Math.floor(250 * (pvMax.value - x.pdv) / pvMax.value)) : 0
    const suivante = x.next_dla && def(x.tour) ? wallMs(x.next_dla) + x.tour * 60000 : null
    out.push(
      ['DLA suivante', suivante ? `${formatDateTime(suivante)}, puis ${formatDateTime(suivante + x.tour * 60000)}` : null],
      ['Durée minimale', duree(x.base_tour_min)],
      ['Poids de l\'équipement', def(x.malus_poids_phy) ? plus((x.malus_poids_phy || 0) + (x.malus_poids_mag || 0)) : null],
      ...(mouches === null ? [['Bonus et malus', plus(bonus)]] : [['Bonus et malus de l\'équipement', plus(bonus - mouches)], ['Mouches', plus(mouches)]]),
      ['Blessures', blessures ? plus(blessures) : null],
      ['Prochain tour', duree(x.tour), true],
    )
  }
  return out.filter((e) => def(e[1]))
})

// Effets d'objets et de mouches : « ATT : +0\+1 | TOUR : -30 min » (physique\magique), additionnés dans l'ordre de MountyHall
const MOUCHE = { Crobate: 'ATT : +0\\+1', Vertie: 'ESQ : +0\\+1', Nabolisant: 'DEG : +0\\+1', Miel: 'REG : +0\\+1', Telaite: 'PV : +5', Xidant: 'Armure : +0\\+1', Lunettes: 'VUE : +0\\+1', Rivatant: 'TOUR : -20 min' }
const ORDRE = ['ATT', 'ESQ', 'DEG', 'REG', 'VUE', 'PV', 'TOUR', 'Armure', 'RM', 'MM']
const RE_EFFET = /^\s*([A-Za-zÀ-ÿ]+) : ([+-]\d+)(?:\\([+-]\d+))?( %| min)?\s*$/
const effets = (t) => (t || '').split('|').filter((e) => RE_EFFET.test(e)).map((e) => e.trim()).join(' | ')
function total (liste) {
  const somme = new Map()
  for (const t of liste) {
    for (const e of (t || '').split('|')) {
      const m = RE_EFFET.exec(e)
      if (!m) continue
      const v = somme.get(m[1]) || { phy: 0, mag: 0, u: m[4] || '' }
      v.phy += +m[2]; v.mag += +(m[3] || 0); somme.set(m[1], v)
    }
  }
  const sg = (n) => (n < 0 ? String(n) : '+' + n)
  const rang = (k) => (ORDRE.indexOf(k) + 1 || 99)
  return [...somme].sort((a, b) => rang(a[0]) - rang(b[0])).map(([k, v]) => `${k} : ${sg(v.phy)}${v.mag ? '\\' + sg(v.mag) : ''}${v.u}`).join(' | ')
}

// Poupée d'équipement : emplacement MountyHall (bits) vers les parties du trõll ; 92 : ceinture (conteneurs)
const ZONES_G = [{ cle: 'tete', lib: 'Tête' }, { cle: 'cou', lib: 'Cou' }, { cle: 'brasD', lib: 'Bras droit' }, { cle: 'ceinture', lib: 'Ceinture' }]
const ZONES_D = [{ cle: 'torse', lib: 'Torse' }, { cle: 'brasG', lib: 'Bras gauche' }, { cle: 'doigts', lib: 'Doigts' }, { cle: 'pieds', lib: 'Pieds' }]
const BITS = [[1, 'tete'], [2, 'cou'], [4, 'torse'], [8, 'brasG'], [16, 'brasD'], [32, 'pieds'], [64, 'doigts']]
const parZone = computed(() => {
  const z = Object.fromEntries([...ZONES_G, ...ZONES_D].map((x) => [x.cle, []]))
  for (const o of r.value?.equipement || []) {
    const cles = o.equipe === 92 ? ['ceinture'] : BITS.filter(([b]) => o.equipe & b).map(([, c]) => c)
    for (const c of cles.length ? cles : ['ceinture']) z[c].push(o)
  }
  return z
})
// Zones posées sur le dessin de MountyHall (309 x 384), découpées à son contour ; le bras droit du trõll est à gauche de l'image
const PARTIES = [
  { cle: 'torse', d: ['M108 88L116 101L168 99L172 83L199 83L204 150L214 212L195 208L160 210L152 222L104 222L98 214L70 218L62 198L78 140L90 97z'] },
  { cle: 'brasD', d: ['M90 97L60 92L36 128L50 148L36 170L38 190L4 192L4 240L20 266L52 266L58 245L70 218L62 198L78 140z'] },
  { cle: 'brasG', d: ['M199 83L225 74L250 108L272 125L282 175L308 178L296 228L262 266L225 272L203 262L205 222L214 212L204 150z'] },
  { cle: 'cou', d: ['M112 62L134 80L142 92L170 94L168 99L116 101L108 88z'] },
  { cle: 'tete', d: ['M112 62L98 42L110 34C112 10 130 0 150 0C174 0 184 20 184 40L182 83L170 94L142 92L134 80z'] },
  { cle: 'ceinture', d: ['M98 222L152 222L160 222L163 262L152 268L98 268z'] },
  { cle: 'doigts', d: ['M70 218L98 214L98 268L92 282L46 276L52 258z', 'M160 210L195 208L205 222L203 262L198 278L160 282L152 268L163 262z'] },
  { cle: 'pieds', d: ['M82 278L98 268L152 268L160 282L200 276L194 300L208 328L246 348L240 372L180 384L148 358L118 380L95 384L26 376L26 344L72 330L90 300z'] },
]

// Compétences et sortilèges : une ligne par capacité, ses niveaux à la suite
const capacites = computed(() => {
  const par = new Map()
  for (const c of r.value?.capacites || []) {
    const type = c.type === 'Sortilège' ? 'Sortilèges' : 'Compétences'
    const g = par.get(type) || new Map()
    const x = g.get(c.nom) || { nom: c.nom, niv: [] }
    x.niv.push(c); g.set(c.nom, x); par.set(type, g)
  }
  return ['Compétences', 'Sortilèges'].filter((t) => par.has(t)).map((type) => ({
    type,
    liste: [...par.get(type).values()].sort((a, b) => a.nom.localeCompare(b.nom)).map((x) => {
      const niv = x.niv.sort((a, b) => (a.niv || 1) - (b.niv || 1))
      return {
        nom: x.nom,
        niveaux: niv.map((c) => (niv.length > 1 || c.niv > 1 ? `niv. ${c.niv || 1} : ` : '') + (def(c.percent) ? c.percent + ' %' : '')).join(' | '),
        values: niv[niv.length - 1].values || '',
      }
    }),
  }))
})

</script>

<style scoped>
.trollarium { max-width: 1040px; font-size: 0.875rem; }
.barre { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; }
.barre > .v-autocomplete { flex: 1 1 260px; }
.min-w-0 { min-width: 0; }

.bloc { border: 1px solid rgba(var(--v-theme-on-surface), 0.12); border-radius: 8px; overflow: hidden; background: rgb(var(--v-theme-surface)); }
.bloc h2 { display: flex; align-items: center; gap: 6px; margin: 0; padding: 5px 10px; font-size: 0.75rem; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase;
  background: rgba(var(--v-theme-on-surface), 0.04); color: rgba(var(--v-theme-on-surface), 0.72); border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.08); }
.compte { font-weight: 500; opacity: 0.7; letter-spacing: 0; }
.pastille { width: 9px; height: 9px; border-radius: 50%; flex: none; }

.puces { display: flex; flex-wrap: wrap; gap: 4px; padding: 8px 10px; }
.puce { padding: 0 9px; border-radius: 12px; font-size: 0.8125rem; line-height: 24px; text-decoration: none; color: inherit; background: rgba(var(--v-theme-on-surface), 0.06); }
.puce:hover { background: rgba(var(--v-theme-on-surface), 0.14); }
.puce.ennemie { background: none; box-shadow: inset 0 0 0 1px var(--c); }
.puce.ennemie:hover { background: color-mix(in srgb, var(--c) 14%, transparent); }

.tete { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.nom { font-size: 1.15rem; font-weight: 700; line-height: 1.2; }
.nom a { color: inherit; text-decoration: none; }
.nom a:hover { text-decoration: underline; }
.sous { opacity: 0.7; }
.sources { margin-left: auto; text-align: right; font-size: 0.75rem; opacity: 0.65; line-height: 1.4; }

.grille { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; align-items: start; }
.grille .large { grid-column: 1 / -1; }
@media (max-width: 760px) { .grille { grid-template-columns: minmax(0, 1fr); } .sources { margin-left: 0; text-align: left; } }

table { width: 100%; border-collapse: collapse; }
.kv th, .kv td, .tab th, .tab td { padding: 3px 10px; text-align: left; vertical-align: top; border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.06); }
.kv tr:last-child > *, .tab tbody tr:last-child > * { border-bottom: 0; }
.kv th { width: 42%; font-weight: 500; opacity: 0.7; }
.tab thead th { font-size: 0.7rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; opacity: 0.6; }
.tab tbody th { font-weight: 600; }
.fort { font-weight: 700; }

.nowrap { white-space: nowrap; }
.defile { overflow-x: auto; }
.tab.serre { width: auto; min-width: 60%; }
.tab.serre td, .tab.serre th { padding-right: 22px; white-space: nowrap; }
.tab.jets { width: 100%; }
.tab.jets td, .tab.jets th { padding: 3px 5px; }
.tab.jets td:first-child, .tab.jets th:first-child { padding-left: 10px; }
@media (max-width: 520px) { .tab.serre td, .tab.serre th { padding: 3px 7px; } .tab.serre tbody th { white-space: normal; } .tab.serre { min-width: 100%; } }
.absente { opacity: 0.45; }
.sien { display: inline-block; padding: 0 6px; border-radius: 4px; font-weight: 700; color: rgb(var(--v-theme-info)); box-shadow: inset 0 0 0 1.5px rgb(var(--v-theme-info)); background: rgba(var(--v-theme-info), 0.1); }
.tab td a { color: inherit; text-decoration: underline dotted; text-underline-offset: 3px; }
.pied { display: flex; flex-wrap: wrap; gap: 2px 18px; padding: 6px 10px; border-top: 1px solid rgba(var(--v-theme-on-surface), 0.06); }
.pied.haut { border-top: 0; border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.06); }
details.pied { display: block; }
details.pied summary { cursor: pointer; opacity: 0.75; }
.vie { display: inline-block; width: 70px; height: 7px; margin-right: 8px; border-radius: 4px; background: rgba(var(--v-theme-on-surface), 0.1); overflow: hidden; vertical-align: middle; }
.vie > span { display: block; height: 100%; }

.poupee { display: grid; grid-template-columns: minmax(0, 1fr) 250px minmax(0, 1fr); gap: 12px; padding: 10px; align-items: start; }
.centre { display: flex; justify-content: center; }
.troll { width: 250px; height: 311px; }
.part path { fill: transparent; mix-blend-mode: multiply; transition: fill 0.15s; }
.part.porte path { fill: rgba(var(--v-theme-info), 0.3); }
.part.actif path { fill: rgba(var(--v-theme-info), 0.75); }
.cote { display: flex; flex-direction: column; gap: 6px; }
.zone { padding: 4px 8px; border-radius: 6px; border-left: 3px solid rgba(var(--v-theme-info), 0.6); background: rgba(var(--v-theme-on-surface), 0.03); }
.zone.vide { border-left-color: rgba(var(--v-theme-on-surface), 0.15); opacity: 0.55; }
.zone.actif { background: rgba(var(--v-theme-info), 0.12); }
.zone .lib { font-size: 0.7rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; opacity: 0.6; }
.objet { line-height: 1.3; }
.objet + .objet { margin-top: 3px; }
.effet { font-size: 0.75rem; opacity: 0.7; }
@media (max-width: 760px) {
  .poupee { grid-template-columns: minmax(0, 1fr); }
  .centre { order: -1; }
  .troll { width: 170px; height: 211px; }
}
</style>
