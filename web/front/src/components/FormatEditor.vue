<template>
  <v-dialog :model-value="modelValue" fullscreen transition="dialog-bottom-transition" @update:model-value="close">
    <v-card class="editor" rounded="0">
      <v-toolbar color="surface" density="comfortable" class="editor-bar">
        <v-btn icon variant="text" aria-label="Fermer" @click="close(false)"><v-icon :icon="mdiClose" /></v-btn>
        <v-toolbar-title>
          <div class="font-weight-bold text-truncate">Format<span class="d-none d-sm-inline"> des notifications</span> {{ hook?.type }}</div>
          <div class="text-body-small text-medium-emphasis">{{ coterie?.nom }}</div>
        </v-toolbar-title>
        <template #append>
          <v-btn variant="text" color="error" class="mr-1" :disabled="!loaded" @click="resetDialog = true">
            <span class="d-none d-sm-inline">Réinitialiser</span><v-icon class="d-sm-none" :icon="mdiRestore" />
          </v-btn>
          <v-btn color="primary" variant="flat" class="mr-2" :disabled="!loaded || !dirty" :loading="saving" @click="save">Enregistrer</v-btn>
        </template>
      </v-toolbar>

      <div v-if="!loaded" class="d-flex justify-center pa-12"><v-progress-circular indeterminate size="48" /></div>

      <div v-else class="editor-body">
        <!-- Navigation des sections -->
        <nav v-if="desktop" class="sections">
          <v-list density="compact" nav color="primary">
            <v-list-subheader class="section-title">Règles</v-list-subheader>
            <v-list-item :active="section === FILTRES" :title="'Filtres'" :prepend-icon="mdiFilterOutline" @click="section = FILTRES" />
            <v-list-item :active="section === ABR" :title="'Abréviations'" :prepend-icon="mdiFormatLetterCase" @click="section = ABR" />
            <v-list-subheader class="section-title">Gabarits</v-list-subheader>
            <v-list-item v-for="k in formatKeys" :key="k" :active="section === k" :title="LABELS[k] || k" @click="section = k" />
          </v-list>
        </nav>
        <div v-else class="px-4 pt-4">
          <v-select v-model="section" :items="sectionItems" label="Section" hide-details />
        </div>

        <main class="content">
          <!-- Filtres -->
          <template v-if="section === FILTRES">
            <h2 class="content-title">Filtres</h2>
            <p class="content-help">Une notification qui contient l'un de ces textes n'est pas transmise. Sensible à la casse. Les filtres s'appliquent <strong>après</strong> les abréviations.</p>
            <div class="rule-list">
              <div v-for="(f, i) in format[FILTRES]" :key="i" class="rule">
                <v-text-field v-model="format[FILTRES][i]" hide-details density="compact" />
                <v-btn icon variant="text" size="small" aria-label="Supprimer le filtre" @click="format[FILTRES].splice(i, 1)"><v-icon :icon="mdiTrashCanOutline" size="18" /></v-btn>
              </div>
              <div class="rule">
                <v-text-field v-model="newFilter" placeholder="Nouveau filtre…" hide-details density="compact" @keydown.enter.prevent="addFilter" />
                <v-btn icon variant="tonal" size="small" color="primary" :disabled="!newFilter" aria-label="Ajouter le filtre" @click="addFilter"><v-icon :icon="mdiPlus" size="18" /></v-btn>
              </div>
            </div>
          </template>

          <!-- Abréviations -->
          <template v-else-if="section === ABR">
            <h2 class="content-title">Abréviations</h2>
            <p class="content-help">Remplacez des textes longs par une forme courte. Sensible à la casse. Les abréviations s'appliquent <strong>avant</strong> les filtres.</p>
            <div class="rule-list">
              <div v-for="key in Object.keys(format[ABR])" :key="key" class="rule">
                <v-text-field :model-value="key" label="Texte" hide-details density="compact" readonly />
                <v-icon :icon="mdiArrowRight" class="mx-1" />
                <v-text-field v-model="format[ABR][key]" label="Remplacé par" hide-details density="compact" />
                <v-btn icon variant="text" size="small" aria-label="Supprimer l'abréviation" @click="delete format[ABR][key]"><v-icon :icon="mdiTrashCanOutline" size="18" /></v-btn>
              </div>
              <div class="rule">
                <v-text-field v-model="newAbrFrom" label="Nouveau texte" hide-details density="compact" />
                <v-icon :icon="mdiArrowRight" class="mx-1" />
                <v-text-field v-model="newAbrTo" label="Remplacé par" hide-details density="compact" @keydown.enter.prevent="addAbr" />
                <v-btn icon variant="tonal" size="small" color="primary" :disabled="!newAbrFrom" aria-label="Ajouter l'abréviation" @click="addAbr"><v-icon :icon="mdiPlus" size="18" /></v-btn>
              </div>
            </div>
          </template>

          <!-- Gabarits -->
          <template v-else-if="format[section]">
            <h2 class="content-title">{{ LABELS[section] || section }}</h2>

            <section v-if="NOTIF in format[section]" class="block">
              <div class="block-title">Gabarit de la notification</div>
              <p class="content-help">Assemblez la notification à partir d'attributs et de texte libre. Glissez les éléments pour les réordonner.</p>
              <TokenEditor v-model="format[section][NOTIF]" :available="tokensFor(section)" :color-of="(t) => colorOf(section, t)" />
            </section>

            <section v-if="ATTR_C in format[section]" class="block">
              <div class="block-title">Attributs construits</div>
              <p class="content-help">Des attributs composés à partir d'autres, réutilisables dans le gabarit.</p>
              <div v-for="name in Object.keys(format[section][ATTR_C])" :key="name" class="built">
                <div class="built-name"><span class="tag tag-built">{{ name }}</span></div>
                <TokenEditor v-model="format[section][ATTR_C][name]" :available="tokensFor(section, [name])" :color-of="(t) => colorOf(section, t)" />
              </div>
            </section>

            <section v-if="ATTR in format[section]" class="block">
              <div class="block-title">Attributs</div>
              <p class="content-help">Texte ajouté avant et après chaque valeur, quand elle est présente.</p>
              <div class="attr-table">
                <div class="attr-row attr-head">
                  <span>Attribut</span><span>Avant</span><span>Après</span>
                </div>
                <div v-for="name in Object.keys(format[section][ATTR])" :key="name" class="attr-row">
                  <span class="tag" :class="section === 'Event' || section === 'Lieu' ? 'tag-common' : 'tag-attr'">{{ name }}</span>
                  <template v-for="field in attrFields(format[section][ATTR][name])" :key="field">
                    <v-text-field
                      :model-value="asText(format[section][ATTR][name][field])"
                      :label="field === 'Préfixe' || field === 'Suffixe' ? undefined : field"
                      :placeholder="field === 'Préfixe' ? 'avant' : field === 'Suffixe' ? 'après' : ''"
                      hide-details density="compact" class="mono-field"
                      @update:model-value="format[section][ATTR][name][field] = $event"
                    />
                  </template>
                </div>
              </div>
            </section>
          </template>
        </main>
      </div>
    </v-card>

    <v-dialog v-model="resetDialog" max-width="440">
      <v-card class="card-outlined">
        <v-card-title class="pt-4">Réinitialiser le format ?</v-card-title>
        <v-card-text>Le format par défaut de SCIZ remplacera toute votre configuration (filtres, abréviations et gabarits).</v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn @click="resetDialog = false">Annuler</v-btn>
          <v-btn color="error" variant="flat" :loading="resetting" @click="reset">Réinitialiser</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </v-dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useDisplay } from 'vuetify'
import { mdiClose, mdiRestore, mdiFilterOutline, mdiFormatLetterCase, mdiTrashCanOutline, mdiPlus, mdiArrowRight } from '@mdi/js'
import TokenEditor from './TokenEditor.vue'
import { getFormat, saveFormat, resetFormat } from '../lib/api'
import { notify } from '../lib/notify'

const props = defineProps({
  modelValue: Boolean,
  hook: { type: Object, default: null },
  coterie: { type: Object, default: null },
})
const emit = defineEmits(['update:modelValue'])

const FILTRES = 'Filtres'
const ABR = 'Abréviations'
const NOTIF = 'Notification'
const ATTR_C = 'Attributs construits'
const ATTR = 'Attributs'
const LABELS = {
  Event: 'Événement (commun)', battleEvent: 'Combats', cdmEvent: 'Connaissance des monstres', aaEvent: 'Analyse anatomique',
  tresorEvent: 'Trésors (événements)', champiEvent: 'Champignons (événements)', tpEvent: 'Portails (événements)', cpEvent: 'Pièges (événements)',
  userEvent: 'Événements utilisateur', followerEvent: 'Suivants', TrollPrivate: 'Trõlls', TrollPrivateCapa: 'Compétences et sorts',
  MobPrivate: 'Monstres', TresorPrivate: 'Trésors', ChampiPrivate: 'Champignons', Lieu: 'Lieux (commun)', Portail: 'Portails', Piege: 'Pièges',
}

const { mdAndUp } = useDisplay()
const desktop = computed(() => mdAndUp.value)
const loaded = ref(false)
const format = ref({})
const initial = ref('')
const section = ref(FILTRES)
const saving = ref(false)
const resetting = ref(false)
const resetDialog = ref(false)
const newFilter = ref('')
const newAbrFrom = ref('')
const newAbrTo = ref('')

const formatKeys = computed(() => Object.keys(format.value).filter((k) => k !== FILTRES && k !== ABR))
const sectionItems = computed(() => [
  { title: 'Filtres', value: FILTRES }, { title: 'Abréviations', value: ABR },
  ...formatKeys.value.map((k) => ({ title: LABELS[k] || k, value: k })),
])
const dirty = computed(() => loaded.value && JSON.stringify(format.value) !== initial.value)

async function load () {
  loaded.value = false
  section.value = FILTRES
  try {
    const res = await getFormat(props.hook.id)
    const f = typeof res.format === 'string' ? JSON.parse(res.format) : res.format
    if (!Array.isArray(f[FILTRES])) f[FILTRES] = []
    if (!f[ABR] || typeof f[ABR] !== 'object') f[ABR] = {}
    format.value = f
    initial.value = JSON.stringify(f)
    loaded.value = true
  } catch (e) {
    notify.error(e.message)
    emit('update:modelValue', false)
  }
}

watch(() => [props.modelValue, props.hook && props.hook.id], ([open]) => { if (open && props.hook) load() }, { immediate: true })

function close (v) {
  if (v) return
  if (dirty.value && !window.confirm('Fermer sans enregistrer les modifications ?')) return
  emit('update:modelValue', false)
}

function addFilter () {
  if (!newFilter.value) return
  format.value[FILTRES].push(newFilter.value)
  newFilter.value = ''
}
function addAbr () {
  if (!newAbrFrom.value) return
  format.value[ABR][newAbrFrom.value] = newAbrTo.value || newAbrFrom.value
  newAbrFrom.value = ''
  newAbrTo.value = ''
}

// Jetons disponibles dans une section : ses attributs (construits ou non) + ceux de l'événement commun / du lieu commun
function tokensFor (key, exclude = []) {
  const f = format.value
  const names = new Set()
  for (const sub of [ATTR_C, ATTR]) {
    if (f[key] && f[key][sub]) Object.keys(f[key][sub]).forEach((n) => names.add(n))
    if (f.Event && f.Event[sub] && sub in f.Event) Object.keys(f.Event[sub]).forEach((n) => names.add(n))
    else if (f.Lieu && f.Lieu[sub]) Object.keys(f.Lieu[sub]).forEach((n) => names.add(n))
  }
  exclude.forEach((n) => names.delete(n))
  return [...names].map((n) => `{${n}}`)
}
function colorOf (key, token) {
  const n = token.slice(1, -1)
  const f = format.value[key] || {}
  if (f[ATTR_C] && n in f[ATTR_C]) return 'ev-suivant'
  if (f[ATTR] && n in f[ATTR] && key !== 'Event' && key !== 'Lieu') return 'ev-cdm'
  return 'secondary'
}
const attrFields = (attr) => Object.keys(attr).filter((k) => k !== 'Attribut')
const asText = (v) => (Array.isArray(v) ? v.join('') : v ?? '')

async function save () {
  saving.value = true
  try {
    const res = await saveFormat(props.hook.id, format.value)
    initial.value = JSON.stringify(format.value)
    notify.success(res.message || 'Format enregistré')
  } catch (e) {
    notify.error(e.message)
  } finally {
    saving.value = false
  }
}

async function reset () {
  resetting.value = true
  try {
    const res = await resetFormat(props.hook.id)
    notify.success(res.message || 'Format réinitialisé')
    resetDialog.value = false
    await load()
  } catch (e) {
    notify.error(e.message)
  } finally {
    resetting.value = false
  }
}
</script>

<style scoped>
.editor { background: rgb(var(--v-theme-background)) !important; }
.editor-bar { border-bottom: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.editor-body { display: flex; min-height: calc(100vh - 56px); }
.sections {
  width: 260px; flex-shrink: 0;
  border-right: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  background: rgb(var(--v-theme-surface));
  overflow-y: auto;
  max-height: calc(100vh - 56px);
  position: sticky; top: 0;
}
.content { flex: 1; padding: 24px 32px 64px; max-width: 980px; }
.content-title { font-size: 1.3rem; font-weight: 750; margin-bottom: 6px; }
.content-help { opacity: 0.7; font-size: 0.92rem; margin-bottom: 12px; }
.block {
  background: rgb(var(--v-theme-surface));
  border: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 14px;
  padding: 18px;
  margin-top: 16px;
}
.block-title { font-weight: 700; margin-bottom: 4px; }
.rule-list { display: flex; flex-direction: column; gap: 8px; max-width: 720px; }
.rule { display: flex; align-items: center; gap: 8px; }
.built { display: grid; grid-template-columns: 200px 1fr; gap: 12px; padding: 12px 0; border-top: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.built:first-of-type { border-top: 0; }
.attr-table { display: flex; flex-direction: column; gap: 6px; }
.attr-row { display: grid; grid-template-columns: minmax(180px, 240px) repeat(auto-fit, minmax(120px, 1fr)); gap: 8px; align-items: center; }
.attr-head { font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; opacity: 0.6; }
.tag {
  display: inline-block;
  padding: 3px 9px;
  border-radius: 7px;
  font-size: 0.85rem;
  font-weight: 600;
}
.tag-built { background: rgba(var(--v-theme-ev-suivant), 0.16); color: rgb(var(--v-theme-ev-suivant)); }
.tag-attr { background: rgba(var(--v-theme-ev-cdm), 0.16); color: rgb(var(--v-theme-ev-cdm)); }
.tag-common { background: rgba(var(--v-theme-secondary), 0.16); color: rgb(var(--v-theme-secondary)); }
.mono-field :deep(input) { font-family: var(--sciz-mono); }
@media (max-width: 959px) {
  .editor-body { flex-direction: column; }
  .content { padding: 16px 16px 48px; }
  .built { grid-template-columns: 1fr; }
  .attr-row { grid-template-columns: 1fr 1fr; }
  .attr-row .tag { grid-column: 1 / -1; justify-self: start; }
  .attr-head { display: none; }
}
</style>
