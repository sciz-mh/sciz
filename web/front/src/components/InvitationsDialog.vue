<template>
  <v-dialog :model-value="open" persistent max-width="640" scrollable>
    <v-card class="invites" rounded="xl">
      <div class="invites-head">
        <v-icon :icon="mdiEmailOpenHeartOutline" size="44" color="primary" />
        <h2 class="invites-title">
          {{ list.length > 1 ? `${list.length} invitations vous attendent` : 'Une invitation vous attend' }}
        </h2>
        <p class="text-body-large text-medium-emphasis">
          Rejoignez une coterie pour partager vos chauves-souris avec son groupe de chasse.
        </p>
      </div>

      <v-card-text class="invites-list">
        <div v-for="c in list" :key="c.id" class="invite">
          <TrollAvatar :src="c.blason_uri" :name="c.nom" :seed="c.id" :size="52" rounded="lg" />
          <div class="invite-body">
            <div class="invite-name">{{ c.nom }} <span class="coterie-num">n° {{ c.id }}</span></div>
            <div v-if="c.desc" class="text-body-medium text-medium-emphasis invite-desc">{{ c.desc }}</div>
          </div>
          <div class="invite-actions">
            <v-btn color="primary" variant="flat" :loading="busy === 'accept' + c.id" :disabled="!!busy" @click="accept(c)">Accepter</v-btn>
            <v-btn variant="text" :loading="busy === 'decline' + c.id" :disabled="!!busy" @click="decline(c)">Refuser</v-btn>
          </div>
        </div>
      </v-card-text>

      <div class="invites-foot">
        <span class="text-body-small text-medium-emphasis">
          En acceptant, vous partagez vos événements, votre profil et votre vue ; vous pourrez le changer à tout moment dans la coterie.
        </span>
        <button type="button" class="later" @click="later">Plus tard</button>
      </div>
    </v-card>
  </v-dialog>
</template>

<script setup>
// Invitations en attente, proposées dès l'ouverture de l'application.
// « Plus tard » les masque jusqu'à la prochaine connexion (ou une nouvelle invitation).
import { computed, ref } from 'vue'
import { mdiEmailOpenHeartOutline } from '@mdi/js'
import TrollAvatar from './TrollAvatar.vue'
import { groups, loadGroups } from '../lib/coteries'
import { acceptInvite, declineInvite } from '../lib/api'
import { notify } from '../lib/notify'
import { session } from '../lib/session'

const KEY = 'sciz.invitationsPlusTard'
const busy = ref(null)
const stored = ref(localStorage.getItem(KEY) || '')
// Le report ne vaut que pour la connexion en cours : chaque connexion a sa propre échéance
const login = computed(() => `${session.user?.id}:${session.exp}|`)
const postponed = computed(() => (stored.value.startsWith(login.value) ? stored.value.slice(login.value.length).split(',') : []))

const list = computed(() => groups.invitations || [])
const ids = computed(() => list.value.map((c) => c.id).sort((a, b) => a - b).join(','))
// Réapparaît si une invitation nouvelle arrive après un « Plus tard »
const open = computed(() => groups.loaded && list.value.length > 0 && !ids.value.split(',').every((id) => postponed.value.includes(id)))

function later () {
  stored.value = login.value + ids.value
  localStorage.setItem(KEY, stored.value)
}

async function act (key, fn, message) {
  busy.value = key
  try {
    await fn()
    notify.success(message)
    await loadGroups(true)
  } catch (e) {
    notify.error(e.message)
  } finally {
    busy.value = null
  }
}
const accept = (c) => act('accept' + c.id, () => acceptInvite(c.id, { sharingEvents: true, sharingProfile: true, sharingView: true, sharingInventaire: true, sharingInventaireGuilde: true }), `Vous avez rejoint « ${c.nom} »`)
const decline = (c) => act('decline' + c.id, () => declineInvite(c.id), `Invitation de « ${c.nom} » refusée`)
</script>

<style scoped>
.invites-head { text-align: center; padding: 32px 28px 8px; }
.invites-title { font-size: 1.5rem; font-weight: 750; margin: 10px 0 6px; line-height: 1.25; }
.invites-list { padding: 16px 24px !important; display: flex; flex-direction: column; gap: 12px; }
.invite {
  display: flex; align-items: center; gap: 16px;
  padding: 14px 16px;
  border-radius: 14px;
  border: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  background: rgba(var(--v-theme-primary), 0.04);
}
.invite-body { flex: 1; min-width: 0; }
.invite-name { font-weight: 700; font-size: 1.08rem; }
.invite-desc { overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
.invite-actions { display: flex; gap: 4px; flex-shrink: 0; }
.invites-foot { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 4px 28px 22px; text-align: center; }
.later { font-size: 0.8rem; opacity: 0.55; text-decoration: underline; background: none; border: 0; color: inherit; cursor: pointer; }
.later:hover { opacity: 0.85; }
@media (max-width: 599px) {
  .invite { flex-wrap: wrap; }
  .invite-actions { width: 100%; }
  .invite-actions .v-btn:first-child { flex: 1; }
}
</style>
