<template>
  <div class="page profil">
    <div class="profil-head">
      <TrollAvatar :src="session.user?.blason_uri" :name="session.user?.nom" :seed="session.user?.id" :size="64" rounded="xl" />
      <div>
        <h1 class="page-title">{{ session.user?.nom }}</h1>
        <div class="page-subtitle">Trõll n° {{ session.user?.id }}<template v-if="evenements !== null"> | {{ evenements.toLocaleString('fr-FR') }} événement{{ evenements > 1 ? 's' : '' }} traité{{ evenements > 1 ? 's' : '' }}</template></div>
      </div>
    </div>

    <div v-if="!loaded" class="grid">
      <v-skeleton-loader v-for="n in 3" :key="n" type="article" class="rounded-lg card-outlined" />
    </div>

    <div v-else class="grid">
      <!-- Adresse SCIZ -->
      <v-card class="card-outlined pa-5 address-card">
        <div class="d-flex align-center ga-2 mb-1">
          <v-icon :icon="mdiEmailFastOutline" color="primary" />
          <h2 class="card-title">Votre adresse SCIZ</h2>
        </div>
        <p class="text-body-medium text-medium-emphasis mb-4">
          Faites suivre les notifications de MountyHall vers cette adresse : SCIZ les lit, les classe et les partage avec vos coteries.
        </p>
        <div class="address" role="button" tabindex="0" @click="copyText(profil.sciz_mail, 'Adresse copiée')" @keydown.enter="copyText(profil.sciz_mail, 'Adresse copiée')">
          <span class="mono address-text">{{ profil.sciz_mail }}</span>
          <v-btn variant="tonal" color="primary" size="small" :prepend-icon="mdiContentCopy">Copier</v-btn>
        </div>
      </v-card>

      <!-- Compte -->
      <v-card class="card-outlined pa-5">
        <div class="d-flex align-center ga-2 mb-4">
          <v-icon :icon="mdiAccountCogOutline" color="primary" />
          <h2 class="card-title">Compte</h2>
        </div>
        <div class="account-grid">
        <v-text-field
          v-model="form.user_mail"
          label="Votre courriel"
          type="email"
          :rules="[mailRule]"
          hint="Utilisé uniquement pour vous renvoyer vos codes de transfert et vérifier l'expéditeur des notifications reçues sur votre adresse SCIZ."
          persistent-hint
          @blur="save"
        />
        <div>
          <div class="field-label">Durée de session : <strong>{{ form.session }} h</strong></div>
          <v-slider v-model="form.session" :min="1" :max="24" :step="1" thumb-label hide-details class="mb-1" />
          <div class="text-body-small text-medium-emphasis">Durée avant déconnexion automatique. Prise en compte à la prochaine connexion.</div>
        </div>
        </div>
      </v-card>

      <!-- MountyHall -->
      <v-card class="card-outlined pa-5 mh-card">
        <div class="d-flex align-center ga-2 mb-4">
          <v-icon :icon="mdiSword" color="primary" />
          <h2 class="card-title">MountyHall</h2>
        </div>
        <div class="mh-grid">
          <div>
            <v-text-field
              v-model="form.pwd_mh"
              label="Mot de passe d'application"
              :type="showPwd ? 'text' : 'password'"
              :append-inner-icon="showPwd ? mdiEyeOff : mdiEye"
              autocomplete="off"
              persistent-hint
              @click:append-inner="showPwd = !showPwd"
              @blur="save"
            >
              <template #message>
                Permet à SCIZ d'appeler les scripts publics de votre trõll.
                <a href="https://sp.mountyhall.com/hashing.php" target="_blank" rel="noopener">Qu'est-ce que c'est ?</a>
              </template>
            </v-text-field>
            <div class="field-label mt-6">Appels automatiques par jour : <strong>{{ form.max_sp_dyn }}</strong></div>
            <v-slider v-model="form.max_sp_dyn" :min="0" :max="16" :step="1" thumb-label hide-details />
            <v-alert v-if="profil.desactive" type="info" variant="tonal" density="compact" class="mt-3 text-body-medium">
              Trõll désactivé côté MountyHall : un seul appel par jour en attendant son retour, puis {{ form.max_sp_dyn }} par jour automatiquement.
            </v-alert>
            <v-alert type="warning" variant="tonal" density="compact" class="mt-3 text-body-medium" :icon="mdiAlertOutline">
              MountyHall fixe des <a href="https://sp.mountyhall.com" target="_blank" rel="noopener">limites journalières</a> par trõll, tous outils confondus. Ne les dépassez pas.
            </v-alert>
          </div>
          <div class="usage">
            <v-progress-circular :model-value="usagePct" :size="132" :width="12" :color="usageColor" bg-color="surface-light">
              <div class="text-center">
                <div class="usage-count">{{ profil.count_sp_dyn || 0 }}</div>
                <div class="text-body-small text-medium-emphasis">sur 24</div>
              </div>
            </v-progress-circular>
            <div class="text-body-medium text-center text-medium-emphasis mt-2">appels aux scripts dynamiques<br>ces dernières 24 heures</div>
            <div class="d-flex flex-column ga-2 mt-4 w-100">
              <v-btn variant="outlined" :prepend-icon="mdiAccountSync" :loading="calling === 'profil4'" :disabled="!!calling" @click="mhCall('profil4')">Rafraîchir mon profil</v-btn>
              <v-btn variant="outlined" :prepend-icon="mdiEyeRefreshOutline" :loading="calling === 'vue2'" :disabled="!!calling" @click="mhCall('vue2')">Rafraîchir ma vue</v-btn>
              <div class="text-body-small text-medium-emphasis text-center">Chaque rafraîchissement consomme 1 appel.</div>
            </div>
          </div>
        </div>
      </v-card>

      <!-- Historique -->
      <v-card class="card-outlined pa-5 calls-card">
        <div class="d-flex align-center ga-2 mb-3">
          <v-icon :icon="mdiHistory" color="primary" />
          <h2 class="card-title">Historique des appels</h2>
          <v-spacer />
          <span v-if="callsEver" class="text-body-small text-medium-emphasis text-right">{{ callsEver.toLocaleString('fr-FR') }} appel{{ callsEver > 1 ? 's' : '' }} au total<br>Historique conservé {{ callsDays }} jours</span>
        </div>
        <v-table v-if="calls.length" density="comfortable" class="calls-table">
          <thead>
            <tr><th>Date</th><th>Script</th><th class="d-none d-sm-table-cell">Origine</th><th>Résultat</th></tr>
          </thead>
          <tbody>
            <tr v-for="(c, i) in calls" :key="i">
              <td class="nowrap">{{ formatDateTime(wallMs(c.time)) }}</td>
              <td>{{ c.nom }}</td>
              <td class="d-none d-sm-table-cell">{{ c.manual ? 'Manuel' : 'Automatique' }}</td>
              <td><v-chip size="small" variant="tonal" :color="c.status === 0 ? 'success' : 'error'">{{ STATUS[c.status] || 'Erreur inconnue' }}</v-chip></td>
            </tr>
          </tbody>
        </v-table>
        <div v-else class="text-body-medium text-medium-emphasis py-4">Aucun appel aux scripts publics pour le moment.</div>
        <div v-if="callsPages > 1" class="d-flex align-center justify-center flex-wrap ga-3 mt-3">
          <v-pagination v-model="callsPage" :length="callsPages" :total-visible="5" density="comfortable" />
          <v-select v-model="callsPage" :items="Array.from({ length: callsPages }, (_, i) => i + 1)" label="Aller à la page" density="compact" hide-details class="page-picker" />
        </div>
      </v-card>

      <!-- Danger -->
      <v-card class="card-outlined pa-5 danger-card">
        <div class="d-flex align-center ga-2 mb-2">
          <v-icon :icon="mdiAlertOctagonOutline" color="error" />
          <h2 class="card-title">Supprimer mon compte</h2>
        </div>
        <p class="text-body-medium text-medium-emphasis mb-4">
          Votre compte SCIZ et vos réglages seront effacés. Les informations déjà partagées avec d'autres membres de vos coteries leur resteront accessibles.
        </p>
        <v-btn color="error" variant="outlined" @click="deleteDialog = true">Supprimer mon compte…</v-btn>
      </v-card>

    </div>

    <v-dialog v-model="deleteDialog" max-width="480">
      <v-card class="card-outlined">
        <v-card-title class="pt-4">Supprimer votre compte SCIZ ?</v-card-title>
        <v-card-text>
          Cette action est définitive. Si vous êtes le seul administrateur d'une coterie, ses autres membres en deviendront administrateurs.
          <v-checkbox v-model="deleteConfirm" label="Je comprends, supprimer mon compte" color="error" hide-details class="mt-3" />
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn @click="deleteDialog = false">Annuler</v-btn>
          <v-btn color="error" variant="flat" :disabled="!deleteConfirm" :loading="deleting" @click="deleteAccount">Supprimer</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  mdiEmailFastOutline, mdiContentCopy, mdiAccountCogOutline, mdiSword, mdiEye, mdiEyeOff, mdiAlertOutline,
  mdiAccountSync, mdiEyeRefreshOutline, mdiHistory, mdiAlertOctagonOutline,
} from '@mdi/js'
import TrollAvatar from '../components/TrollAvatar.vue'
import { getProfil, saveProfil, deleteProfil, countOwnEvents, getMhCalls, doMhCall } from '../lib/api'
import { session, clearSession } from '../lib/session'
import { copyText, notify } from '../lib/notify'
import { formatDateTime, wallMs } from '../lib/time'
import { resetGroups } from '../lib/coteries'

const STATUS = { 0: 'Succès', 1: 'Paramètres incorrects', 2: 'Trõll inexistant', 3: 'Mot de passe incorrect', 4: 'Entretien MountyHall', 5: 'Scripts désactivés', 6: 'Trõll désactivé' }
const mailRule = (v) => !v || /^[^\s@<>()[\]\\,;:"]+@[^\s@<>()[\]\\,;:"]+\.[a-zA-Z]{2,}$/.test(v.trim()) || 'Adresse courriel invalide'

const router = useRouter()
const loaded = ref(false)
const profil = reactive({})
const form = reactive({ user_mail: '', session: 1, pwd_mh: '', max_sp_dyn: 0 })
const initial = ref('')
const saving = ref(false)
const showPwd = ref(false)
const calling = ref(null)
const calls = ref([])
const callsTotal = ref(0)
const callsEver = ref(0)
const callsDays = ref(30)
const evenements = ref(null)
const callsPage = ref(1)
const deleteDialog = ref(false)
const deleteConfirm = ref(false)
const deleting = ref(false)

const callsPages = computed(() => Math.ceil(callsTotal.value / 10))
const usagePct = computed(() => Math.min(100, ((profil.count_sp_dyn || 0) / 24) * 100))
const usageColor = computed(() => {
  const n = profil.count_sp_dyn || 0
  if (n <= form.max_sp_dyn) return 'success'
  return n <= 18 ? 'warning' : 'error'
})
const snapshot = () => JSON.stringify({ ...form, user_mail: form.user_mail.trim(), pwd_mh: form.pwd_mh.trim() })

async function load () {
  const p = await getProfil()
  Object.assign(profil, p)
  Object.assign(form, {
    user_mail: p.user_mail || '',
    session: Number(p.session) || 1,
    pwd_mh: p.pwd_mh || '',
    max_sp_dyn: Number(p.max_sp_dyn) || 0,
  })
  initial.value = snapshot()
  loaded.value = true
}

// Enregistrement automatique : à la sortie d'un champ, ou après une pause de saisie
let timer = null
let pending = false
watch(form, () => {
  clearTimeout(timer)
  timer = setTimeout(save, 1200)
})
async function save () {
  clearTimeout(timer)
  if (!loaded.value || snapshot() === initial.value) return
  if (mailRule(form.user_mail) !== true) return // le champ affiche déjà l'erreur
  if (saving.value) { pending = true; return }
  saving.value = true
  const snap = snapshot()
  try {
    const res = await saveProfil(JSON.parse(snap))
    // Nouveau mot de passe : le serveur choisit le nombre d'appels par défaut
    if (form.max_sp_dyn === JSON.parse(snap).max_sp_dyn && res.max_sp_dyn !== undefined) {
      form.max_sp_dyn = res.max_sp_dyn
      initial.value = JSON.stringify({ ...JSON.parse(snap), max_sp_dyn: res.max_sp_dyn })
    } else initial.value = snap
    notify.success('Profil enregistré')
  } catch (e) {
    notify.error(e.message)
  } finally {
    saving.value = false
    if (pending) { pending = false; save() }
  }
}

async function loadCalls () {
  try {
    const res = await getMhCalls(callsPage.value)
    calls.value = res.calls || []
    callsTotal.value = res.total || 0
    callsEver.value = res.depuis_toujours ?? callsTotal.value
    callsDays.value = res.jours || 30
  } catch (e) {
    notify.error(e.message)
  }
}

async function mhCall (script) {
  calling.value = script
  try {
    const res = await doMhCall(script)
    profil.count_sp_dyn = (profil.count_sp_dyn || 0) + 1
    notify.success(res.message || 'Appel effectué')
    callsPage.value = 1
    loadCalls()
  } catch (e) {
    notify.error(e.message)
  } finally {
    calling.value = null
  }
}

async function deleteAccount () {
  deleting.value = true
  try {
    await deleteProfil()
    clearSession()
    resetGroups()
    router.push('/')
  } catch (e) {
    notify.error(e.message)
    deleting.value = false
  }
}

watch(callsPage, loadCalls)
onMounted(async () => {
  try { await load() } catch (e) { notify.error(e.message) }
  loadCalls()
  countOwnEvents().then((r) => { evenements.value = r.total }).catch(() => {})
})
</script>

<style scoped>
.profil { max-width: 980px; }
.profil-head { display: flex; align-items: center; gap: 16px; margin-bottom: 24px; }
.grid { display: grid; grid-template-columns: 1fr; gap: 16px; }
.account-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; align-items: start; }
.card-title { font-size: 1.05rem; font-weight: 700; }
.field-label { font-size: 0.92rem; margin-bottom: 2px; }
.address {
  display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
  justify-content: space-between;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(var(--v-theme-primary), 0.07);
  border: thin dashed rgba(var(--v-theme-primary), 0.4);
  cursor: pointer;
}
.address-text { font-size: 1rem; font-weight: 600; word-break: break-all; }
.mh-grid { display: grid; grid-template-columns: 1fr 260px; gap: 28px; align-items: start; }
.usage { display: flex; flex-direction: column; align-items: center; }
.usage-count { font-size: 2rem; font-weight: 800; line-height: 1; }
.page-picker { flex: 0 0 160px; }
.nowrap { white-space: nowrap; }
.calls-table { background: transparent; }
.danger-card { border-color: rgba(var(--v-theme-error), 0.35) !important; }
@media (max-width: 959px) {
  .account-grid { grid-template-columns: 1fr; }
  .mh-grid { grid-template-columns: 1fr; }
}
</style>
