<template>
  <div class="coterie-detail">
    <!-- En-tête -->
    <div class="detail-head">
      <TrollAvatar :src="draft.blason_uri || coterie.blason_uri" :name="draft.nom || coterie.nom" :seed="coterie.id" :size="64" rounded="xl" />
      <div class="min-w-0 flex-grow-1">
        <h2 class="detail-title">{{ draft.nom || coterie.nom }} <span class="coterie-num">n° {{ coterie.id }}</span></h2>
        <div class="d-flex flex-wrap ga-2 mt-1">
          <v-chip v-if="!coterie.grouped" size="small" variant="tonal">Coterie personnelle</v-chip>
          <v-chip v-else-if="invitation" size="small" variant="tonal" color="info">Invitation reçue</v-chip>
          <v-chip v-else-if="isAdmin" size="small" variant="tonal" color="primary" :prepend-icon="mdiShieldCrownOutline">Administrateur</v-chip>
          <v-chip v-else size="small" variant="tonal">Membre</v-chip>
          <v-chip v-if="coterie.grouped && loaded" size="small" variant="text" :prepend-icon="mdiAccountMultipleOutline">{{ memberCount }} membre{{ memberCount > 1 ? 's' : '' }}{{ inviteCount ? ` (+${inviteCount} invitation${inviteCount > 1 ? 's' : ''})` : '' }}</v-chip>
        </div>
      </div>
      <v-menu v-if="coterie.grouped && !invitation" location="bottom end">
        <template #activator="{ props: p }">
          <v-btn v-bind="p" icon variant="text" aria-label="Plus d'actions"><v-icon :icon="mdiDotsVertical" /></v-btn>
        </template>
        <v-list density="comfortable">
          <v-list-item :prepend-icon="mdiExitRun" title="Quitter la coterie" :disabled="isAdmin && partages.admins.length <= 1" @click="leaveDialog = true" />
        </v-list>
      </v-menu>
    </div>

    <!-- Invitation en attente -->
    <v-card v-if="invitation" class="card-outlined invite-card pa-5 mb-4">
      <div class="d-flex align-center ga-2 mb-2">
        <v-icon :icon="mdiEmailOpenHeartOutline" color="info" />
        <span class="font-weight-bold">Vous êtes invité à rejoindre cette coterie</span>
      </div>
      <p class="text-body-medium text-medium-emphasis mb-3">{{ coterie.desc || 'Choisissez ce que vous partagerez avec ses membres, puis acceptez l\'invitation.' }}</p>
      <div v-if="mine" class="share-grid mb-4">
        <ShareSwitch v-model="mine.partage.sharingEvents" :icon="mdiBat" title="Mes événements" text="Mes notifications apparaissent dans la volière de la coterie." />
        <ShareSwitch v-model="mine.partage.sharingProfile" :icon="mdiCardAccountDetailsOutline" title="Mon profil" text="Mes caractéristiques, PV, position, équipement porté, mouches, gowaps…" />
        <ShareSwitch v-model="mine.partage.sharingView" :icon="mdiEyeOutline" title="Ma vue" text="Ce que voit mon trõll." />
        <ShareSwitch v-model="mine.partage.sharingInventaire" :icon="mdiBagPersonalOutline" title="Mon inventaire" text="Mon sac, ma tanière et le chargement de mes gowaps." />
        <ShareSwitch v-model="mine.partage.sharingInventaireGuilde" :icon="mdiWarehouse" title="Mon inventaire de guilde" text="Les grandes tanières de ma guilde." />
      </div>
      <div class="d-flex ga-2 flex-wrap">
        <v-btn color="primary" variant="flat" :loading="busy === 'accept'" @click="accept">Accepter l'invitation</v-btn>
        <v-btn variant="text" :loading="busy === 'decline'" @click="decline">Décliner</v-btn>
      </div>
    </v-card>

    <template v-else>
      <v-tabs v-model="tab" color="primary" class="mb-4 tabs" density="comfortable">
        <v-tab value="general">Général</v-tab>
        <v-tab v-if="coterie.grouped" value="membres">
          Membres
          <v-badge v-if="loaded" :content="inviteCount ? `${memberCount} (+${inviteCount})` : memberCount" inline color="surface-variant" />
        </v-tab>
        <v-tab value="integrations">Intégrations</v-tab>
        <v-tab v-if="showFiltersTab" value="filtres">Filtres</v-tab>
        <v-tab v-if="isAdmin" value="messages">Messages SCIZ</v-tab>
      </v-tabs>

      <v-window v-model="tab" class="overflow-visible">
        <!-- Général -->
        <v-window-item value="general">
          <v-card class="card-outlined pa-5 mb-4">
            <div class="section-title mb-3">Identité</div>
            <div class="identity">
              <v-text-field v-model="draft.nom" label="Nom" :readonly="!isAdmin" :counter="isAdmin ? 150 : undefined" maxlength="150" @blur="saveIdentity" />
              <v-text-field v-model="draft.blason_uri" label="Adresse de l'image du blason" :readonly="!isAdmin" placeholder="https://…" hint="Lien vers une image (PNG, JPG…)" persistent-hint @blur="saveIdentity" />
              <v-textarea v-model="draft.desc" label="Description" :readonly="!isAdmin" rows="2" auto-grow :counter="isAdmin ? 250 : undefined" maxlength="250" class="identity-full" @blur="saveIdentity" />
            </div>
            <div v-if="!isAdmin" class="text-body-small text-medium-emphasis">Seuls les administrateurs peuvent modifier l'identité de la coterie.</div>
          </v-card>

          <v-card v-if="coterie.grouped && mine" class="card-outlined pa-5">
            <div class="section-title mb-1">Ce que je partage</div>
            <p class="text-body-medium text-medium-emphasis mb-3">Avec les membres de « {{ coterie.nom }} ».</p>
            <div class="share-grid">
              <ShareSwitch :model-value="mine.partage.sharingEvents" @update:model-value="saveMine('sharingEvents', $event)" :icon="mdiBat" title="Mes événements" text="Mes notifications apparaissent dans la volière de la coterie." />
              <ShareSwitch :model-value="mine.partage.sharingProfile" @update:model-value="saveMine('sharingProfile', $event)" :icon="mdiCardAccountDetailsOutline" title="Mon profil" text="Mes caractéristiques, PV, position, équipement porté, mouches, gowaps…" />
              <ShareSwitch :model-value="mine.partage.sharingView" @update:model-value="saveMine('sharingView', $event)" :icon="mdiEyeOutline" title="Ma vue" text="Ce que voit mon trõll." />
              <ShareSwitch :model-value="mine.partage.sharingInventaire" @update:model-value="saveMine('sharingInventaire', $event)" :icon="mdiBagPersonalOutline" title="Mon inventaire" text="Mon sac, ma tanière et le chargement de mes gowaps." />
              <ShareSwitch :model-value="mine.partage.sharingInventaireGuilde" @update:model-value="saveMine('sharingInventaireGuilde', $event)" :icon="mdiWarehouse" title="Mon inventaire de guilde" text="Les grandes tanières de ma guilde." />
              <ShareSwitch :model-value="mine.partage.hookPropagation" @update:model-value="saveMine('hookPropagation', $event)" :icon="mdiBroadcast" title="Diffusion" text="Mes événements sont relayés par les intégrations (Discord, Miaou, Desktop…)." />
            </div>
          </v-card>
          <v-card v-if="!coterie.grouped" class="card-outlined pa-5">
            <div class="d-flex ga-3">
              <v-icon :icon="mdiInformationOutline" color="info" />
              <div class="text-body-medium">
                Votre coterie personnelle ne contient que vos propres événements. Pour partager avec d'autres trõlls,
                <a href="#" @click.prevent="$emit('create')">créez une coterie de groupe</a>.
              </div>
            </div>
          </v-card>
        </v-window-item>

        <!-- Membres -->
        <v-window-item v-if="coterie.grouped" value="membres">
          <v-card class="card-outlined mb-4">
            <div v-if="!loaded" class="pa-4"><v-skeleton-loader type="list-item-avatar@4" /></div>
            <v-list v-else lines="one" density="compact" class="py-0 members">
              <v-list-item v-for="m in members" :key="m.partage.user_id" class="member">
                <template #prepend>
                  <TrollAvatar :src="m.blason_uri" :name="m.nom" :seed="m.partage.user_id" :size="32" class="mr-3" />
                </template>
                <div class="d-flex align-center flex-wrap ga-1">
                  <span class="font-weight-medium">{{ m.nom }}</span>
                  <span class="text-medium-emphasis">({{ m.partage.user_id }})</span>
                  <v-chip v-if="m.partage.user_id === session.user.id" size="x-small" variant="tonal">vous</v-chip>
                  <v-chip v-if="m.partage.admin" size="x-small" color="primary" variant="tonal">Admin</v-chip>
                  <span class="ml-1 d-inline-flex">
                    <ShareIcon :on="m.partage.sharingEvents" :icon="mdiBat" label="Événements" />
                    <ShareIcon :on="m.partage.sharingProfile" :icon="mdiCardAccountDetailsOutline" label="Profil" />
                    <ShareIcon :on="m.partage.sharingView" :icon="mdiEyeOutline" label="Vue" />
                    <ShareIcon :on="m.partage.sharingInventaire" :icon="mdiBagPersonalOutline" label="Inventaire" />
                    <ShareIcon :on="m.partage.sharingInventaireGuilde" :icon="mdiWarehouse" label="Inventaire de guilde" />
                    <ShareIcon :on="m.partage.hookPropagation" :icon="mdiBroadcast" label="Diffusion des événements sur les intégrations" :bouton="canManage(m)" class="ml-2" @click="togglePropagation(m)" />
                  </span>
                </div>
                <template #append>
                  <div v-if="canManage(m)" class="d-flex align-center">
                    <span v-if="!m.appels?.cle" class="text-body-small text-medium-emphasis">sans mot de passe d'application</span>
                    <template v-else>
                      <v-btn icon variant="text" size="small" :aria-label="'Rafraîchir le profil de ' + m.nom" :loading="busy === 'appel' + m.partage.user_id + 'profil4'" :disabled="attente(m, 'profil4')" @click="appelle(m, 'profil4')"><v-icon :icon="mdiAccountSync" size="20" /><v-tooltip activator="parent">Rafraîchir son profil à sa place<br>Dernier profil : {{ quand(m.appels.profil4) }}<br>{{ dyn(m) }}</v-tooltip></v-btn>
                      <v-btn icon variant="text" size="small" :aria-label="'Rafraîchir la vue de ' + m.nom" :loading="busy === 'appel' + m.partage.user_id + 'vue2'" :disabled="attente(m, 'vue2')" @click="appelle(m, 'vue2')"><v-icon :icon="mdiEyeRefreshOutline" size="20" /><v-tooltip activator="parent">Rafraîchir sa vue à sa place<br>Dernière vue : {{ quand(m.appels.vue2) }}<br>{{ dyn(m) }}</v-tooltip></v-btn>
                    </template>
                  </div>
                </template>
              </v-list-item>
            </v-list>
          </v-card>


          <v-card v-if="loaded && (partages.pending.length || isAdmin)" class="card-outlined pa-5">
            <div class="section-title mb-3">Invitations</div>
            <div v-if="partages.pending.length" class="d-flex flex-wrap ga-2 mb-4">
              <v-chip
                v-for="p in partages.pending"
                :key="p.partage.user_id"
                variant="outlined"
                :prepend-icon="mdiClockOutline"
                :closable="isAdmin"
                :close-label="'Annuler l\'invitation de ' + p.nom"
                :disabled="busy === 'cancel' + p.partage.user_id"
                @click:close="cancelInvite(p)"
              >
                {{ p.nom }} (en attente)
              </v-chip>
            </div>
            <v-autocomplete
              v-if="isAdmin"
              v-model="inviteSel"
              v-model:search="inviteSearch"
              :items="invitableFiltered"
              item-title="nom"
              item-value="id"
              :custom-filter="trollFilter"
              :loading="invitableLoading || busy === 'invite'"
              :disabled="busy === 'invite'"
              label="Inviter des trõlls"
              placeholder="Nom ou numéro…"
              no-data-text="Aucun trõll à inviter"
              hide-details
              @focus="loadInvitable"
              @update:model-value="invite"
            >
              <template #item="{ props: itemProps, item }">
                <v-list-item v-bind="itemProps" :title="item.nom" :subtitle="'n° ' + item.id">
                  <template #prepend>
                    <TrollAvatar :src="item.blason_uri" :name="item.nom" :seed="item.id" :size="30" class="mr-3" />
                  </template>
                </v-list-item>
              </template>
            </v-autocomplete>
            <div v-if="isAdmin" class="text-body-small text-medium-emphasis mt-2">L'invitation part dès que vous choisissez un trõll. Cliquez sur la croix d'une invitation en attente pour l'annuler.</div>
          </v-card>
          <v-card v-if="loaded && isAdmin" class="card-outlined danger pa-5 mt-4">
            <div class="section-title mb-1 text-error">Zone de danger</div>
            <p class="text-body-medium text-medium-emphasis mb-3">Droits d'administration, exclusion d'un membre, suppression de la coterie.</p>
            <div class="d-flex flex-wrap align-center ga-2">
              <v-select v-model="cible" :items="members.filter((m) => m.partage.user_id !== session.user.id)" :item-title="(m) => `${m.nom} (${m.partage.user_id})${m.partage.admin ? ' : admin' : ''}`" item-value="partage.user_id" return-object label="Membre" density="compact" hide-details class="cible" />
              <v-btn v-if="cible && !cible.partage.admin" variant="outlined" :prepend-icon="mdiShieldCrownOutline" @click="promote(cible)">Nommer administrateur</v-btn>
              <v-btn v-if="cible && cible.partage.admin" variant="outlined" :prepend-icon="mdiShieldOffOutline" :disabled="partages.admins.length <= 1" @click="demote(cible)">Retirer les droits</v-btn>
              <v-btn v-if="cible" variant="outlined" color="error" :prepend-icon="mdiAccountRemoveOutline" :disabled="cible.partage.admin && partages.admins.length <= 1" @click="excludeTarget = cible">Exclure</v-btn>
            </div>
            <v-divider class="my-4" />
            <v-btn variant="flat" color="error" :prepend-icon="mdiTrashCanOutline" @click="deleteDialog = true">Supprimer la coterie</v-btn>
          </v-card>
        </v-window-item>

        <!-- Intégrations -->
        <v-window-item value="integrations">
          <div class="hooks">
            <v-card v-for="h in hooks.filter((x) => HOOKS[x.type])" :key="h.id" class="card-outlined hook pa-5">
              <div class="d-flex align-center ga-3 mb-2">
                <img :src="image('logo-' + h.type.toLowerCase())" alt="" class="hook-logo">
                <div class="flex-grow-1">
                  <div class="font-weight-bold">{{ h.type }}</div>
                  <div class="text-body-small" :class="hookStatus(h).cls">{{ hookStatus(h).text }}</div>
                </div>
                <v-btn v-if="h.type === 'Discord'" icon variant="text" size="small" aria-label="Comprendre les couleurs des notifications" @click="couleurs = true"><v-icon :icon="mdiInformationOutline" /><v-tooltip activator="parent" text="Comprendre les couleurs des notifications" /></v-btn>
                <v-menu v-if="isAdmin && h.jwt" location="bottom end">
                  <template #activator="{ props: p }">
                    <v-btn v-bind="p" icon variant="text" size="small" :aria-label="'Options ' + h.type"><v-icon :icon="mdiDotsVertical" /></v-btn>
                  </template>
                  <v-list density="comfortable">
                    <v-list-item :prepend-icon="mdiKeyChange" title="Régénérer le jeton…" base-color="error" @click="regenHook = h" />
                  </v-list>
                </v-menu>
              </div>
              <p class="text-body-medium text-medium-emphasis hook-desc">{{ HOOKS[h.type]?.desc }}</p>

              <ol v-if="h.jwt && HOOKS[h.type]?.steps" class="steps text-body-medium">
                <li v-for="(s, i) in HOOKS[h.type].steps" :key="i">{{ s }}</li>
              </ol>

              <div class="d-flex flex-wrap ga-2 mt-auto pt-3">
                <template v-if="h.jwt">
                  <v-btn v-if="h.type === 'Discord'" variant="tonal" :href="DISCORD_INVITE" target="_blank" rel="noopener" :prepend-icon="mdiOpenInNew">Inviter le bot</v-btn>
                  <v-btn color="primary" variant="flat" :prepend-icon="mdiContentCopy" @click="copyHook(h)">{{ HOOKS[h.type]?.copyLabel || 'Copier le jeton' }}</v-btn>
                </template>
                <v-btn v-else color="primary" variant="tonal" :prepend-icon="mdiKeyPlus" :loading="busy === 'hook' + h.id" @click="renew(h)">Générer un jeton</v-btn>
              </div>
            </v-card>

            <v-card class="card-outlined hook pa-5">
              <div class="d-flex align-center ga-3 mb-2">
                <img :src="image('logo-mh')" alt="" class="hook-logo">
                <div class="font-weight-bold">Extension MountyHall</div>
              </div>
              <p class="text-body-medium text-medium-emphasis hook-desc">Ce que la coterie sait s'affiche dans le jeu : trõlls, monstres, trésors, pièges, événements et carte. Aucun jeton à copier, elle utilise votre compte MountyHall.</p>
              <p class="text-body-medium text-medium-emphasis hook-desc">Pour l'activer : dans MountyHall, ouvrez <strong>Options &gt; Extension</strong> et cochez SCIZ.</p>
              <div class="d-flex flex-wrap ga-2 mt-auto pt-3"><v-btn variant="tonal" href="/sciz.js" target="_blank" :prepend-icon="mdiOpenInNew">Voir le script</v-btn></div>
            </v-card>

            <!-- Personnel : chacun l'active pour lui, sur ce navigateur -->
            <v-card v-if="mine && desktop.pret" class="card-outlined hook pa-5">
              <div class="d-flex align-center ga-3 mb-2">
                <v-icon :icon="mdiBellRingOutline" size="36" color="primary" />
                <div class="flex-grow-1">
                  <div class="font-weight-bold">Desktop</div>
                  <div class="text-body-small" :class="surDesktop ? 'text-success' : 'text-medium-emphasis'">{{ surDesktop ? 'Activé pour vous sur ce navigateur' : 'Pas activé sur ce navigateur' }}</div>
                </div>
              </div>
              <p class="text-body-medium text-medium-emphasis hook-desc">Les notifications de la coterie s'affichent sur votre ordinateur, même quand SCIZ est fermé : il suffit que le navigateur tourne. Réglage personnel, propre à chaque navigateur.</p>
              <p class="text-body-medium text-medium-emphasis hook-desc">Un événement partagé dans plusieurs de vos coteries ne s'affiche qu'une fois.</p>
              <p v-if="!desktop.possible" class="text-body-medium text-warning">Ce navigateur ne sait pas recevoir ces notifications.</p>
              <p v-else-if="desktop.bloque" class="text-body-medium text-warning">Les notifications de SCIZ sont bloquées. Autorisez-les pour ce site dans votre navigateur, puis rechargez la page.</p>
              <label v-if="surDesktop && desktop.possible && !desktop.bloque" class="d-flex align-center ga-2 text-body-medium">
                <input type="checkbox" :checked="desktop.alertes.includes(coterie.id)" :disabled="busy === 'desktop'" @change="alertesSeules($event.target)">
                <span>Seulement les alertes de SCIZ<v-tooltip activator="parent">Celles activées dans l'onglet « Messages SCIZ » de cette coterie</v-tooltip></span>
              </label>
              <div v-if="desktop.possible && !desktop.bloque" class="d-flex flex-wrap ga-2 mt-auto pt-3">
                <v-btn v-if="surDesktop" variant="tonal" :loading="busy === 'desktop'" @click="changeDesktop(desktop.coteries.filter((id) => id !== coterie.id))">Désactiver</v-btn>
                <v-btn v-if="surDesktop" variant="tonal" :loading="busy === 'desktop-test'" @click="essaieDesktop">Tester<v-tooltip activator="parent">Renvoie votre dernière notification sur ce navigateur</v-tooltip></v-btn>
                <v-btn v-if="!surDesktop" color="primary" variant="flat" :loading="busy === 'desktop'" @click="changeDesktop([...desktop.coteries, coterie.id])">Activer</v-btn>
                <v-btn v-if="mesCoteries.some((id) => id !== coterie.id && !desktop.coteries.includes(id))" variant="tonal" :disabled="busy === 'desktop'" @click="changeDesktop(mesCoteries)">Activer pour toutes mes coteries</v-btn>
              </div>
            </v-card>
          </div>
        </v-window-item>

        <!-- Filtres -->
        <v-window-item v-if="showFiltersTab" value="filtres">
          <ShareFilters
            v-if="coterie.grouped && showMineFilters"
            :model-value="mine.partage.filtres" :hooks="hooks"
            title="Filtrer mes événements" :text="`Ce qui est filtré n'est pas montré aux autres membres de « ${coterie.nom} ». Vous le voyez toujours.`"
            @update:model-value="saveMineFilters"
          />
          <ShareFilters
            v-if="coterie.grouped && isAdmin"
            :model-value="coterieFiltres" :hooks="hooks" :class="{ 'mt-4': showMineFilters }"
            title="Filtrer les événements de la coterie" text="Réglage des administrateurs, appliqué à tous les membres après l'application des filtres individuels."
            @update:model-value="saveCoterieFilters"
          />
          <ShareFilters
            v-if="!coterie.grouped && showMineFilters"
            :model-value="mine.partage.filtres" :hooks="hooks" :voliere="false"
            title="Filtrer mes événements" text="Ce qui est filtré n'est pas envoyé aux intégrations cochées. Votre Volière garde tout."
            @update:model-value="saveMineFilters"
          />
        </v-window-item>

        <!-- Messages automatiques -->
        <v-window-item v-if="isAdmin" value="messages">
          <v-card class="card-outlined pa-5">
            <div class="section-title">Messages automatiques</div>
            <p class="text-body-medium text-medium-emphasis mb-2">SCIZ écrit lui-même dans les salons Discord et Miaou de la coterie. Les alertes viennent sous la notification. Réglage des administrateurs.</p>
            <div v-for="a in MESSAGES" :key="a.cle" class="message" :class="{ on: actif(a) }">
              <label class="message-nom">
                <input type="checkbox" role="switch" class="bascule" :checked="actif(a)" @change="saveMessage(a, $event.target.checked)">
                <v-icon :icon="a.icon" size="20" class="message-icone" />
                <span>
                  <span class="text-body-medium font-weight-medium">{{ a.titre }}</span>
                  <span class="d-block text-body-small text-medium-emphasis">{{ a.texte }}</span>
                </span>
              </label>
              <div class="message-reglages text-body-small">
                <label v-if="a.seuil">
                  {{ a.avant }}
                  <input type="number" min="1" :max="a.max" :value="seuil(a)" :aria-label="`${a.titre} : seuil`" @change="saveSeuil(a, $event.target)">
                  {{ a.unite }}
                </label>
                <label v-if="a.cle === 'malus_pv'">
                  ou de
                  <input type="number" min="1" max="99" :value="messages.malus_pct || PCT" :aria-label="`${a.titre} : seuil en %`" @change="savePct($event.target)">
                  % de ses PV
                </label>
                <label><input type="checkbox" :checked="everyone(a)" :aria-label="`${a.titre} : prévenir avec @everyone`" @change="saveEveryone(a, $event.target.checked)"> Prévenir avec @everyone</label>
              </div>
            </div>
          </v-card>
        </v-window-item>
      </v-window>

    </template>

    <!-- Dialogues -->

    <ConfirmDialog
      :model-value="!!regenHook"
      title="Régénérer le jeton ?"
      :text="`L'ancien jeton ${regenHook?.type} cessera de fonctionner : il faudra refaire l'enregistrement (commande ou configuration) partout où il était utilisé.`"
      confirm="Régénérer"
      :loading="busy === 'hook' + regenHook?.id"
      @update:model-value="regenHook = null"
      @confirm="renew(regenHook, true)"
    />
    <ConfirmDialog
      :model-value="!!excludeTarget"
      title="Exclure ce membre ?"
      :text="`${excludeTarget?.nom} ne verra plus les événements partagés dans « ${coterie.nom} », et ses membres ne verront plus les siens.`"
      confirm="Exclure"
      :loading="busy === 'exclude'"
      @update:model-value="excludeTarget = null"
      @confirm="exclude(excludeTarget)"
    />
    <ConfirmDialog
      :model-value="!!depasse"
      title="Dépasser sa limite ?"
      :text="depasse ? `${depasse.message} Dépassements : ${depasse.faits}/${depasse.permis}.` : ''"
      confirm="Appeler"
      color="warning"
      :loading="!!depasse && busy === 'appel' + depasse.m.partage.user_id + depasse.script"
      @update:model-value="depasse = null"
      @confirm="appelle(depasse.m, depasse.script, true)"
    />
    <CouleursDialog v-model="couleurs" />
    <ConfirmDialog v-model="leaveDialog" title="Quitter la coterie ?" :text="`Vous ne verrez plus les événements partagés dans « ${coterie.nom} », et ses membres ne verront plus les vôtres.`" confirm="Quitter" :loading="busy === 'leave'" @confirm="leave" />
    <ConfirmDialog v-model="deleteDialog" title="Supprimer la coterie ?" :text="`« ${coterie.nom} » sera supprimée pour tous ses membres. Les informations déjà partagées resteront accessibles à ceux qui les ont reçues.`" confirm="Supprimer" :loading="busy === 'delete'" @confirm="remove" />
  </div>
</template>

<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import {
  mdiShieldCrownOutline, mdiShieldOffOutline, mdiAccountMultipleOutline, mdiDotsVertical, mdiExitRun, mdiTrashCanOutline,
  mdiEmailOpenHeartOutline, mdiBat, mdiCardAccountDetailsOutline, mdiEyeOutline, mdiBagPersonalOutline, mdiWarehouse, mdiBroadcast, mdiInformationOutline, mdiAccountRemoveOutline,
  mdiAccountSync, mdiEyeRefreshOutline, mdiClockOutline, mdiOpenInNew, mdiContentCopy, mdiKeyChange, mdiKeyPlus, mdiBellRingOutline, mdiCalendarStarOutline,
  mdiSwordCross, mdiSkullOutline, mdiPaw, mdiWaterOutline, mdiHeartBroken, mdiTarget,
} from '@mdi/js'
import TrollAvatar from './TrollAvatar.vue'
import ShareSwitch from './ShareSwitch.vue'
import ShareFilters from './ShareFilters.vue'
import ShareIcon from './ShareIcon.vue'
import ConfirmDialog from './ConfirmDialog.vue'
import CouleursDialog from './CouleursDialog.vue'
import { appelMembre, getPartages, getInvitableUsers, setGroup, acceptInvite, declineInvite, deleteOwnShare, deleteGroup, renewHook } from '../lib/api'
import { session } from '../lib/session'
import { copyText, notify } from '../lib/notify'
import { image } from '../lib/images'
import { allMemberCoteries } from '../lib/coteries'
import { formatDateTime } from '../lib/time'
import { chargeDesktop, desktop, regleDesktop, testeDesktop } from '../lib/desktop'

const props = defineProps({
  coterie: { type: Object, required: true },
  invitation: Boolean,
})
const emit = defineEmits(['changed', 'gone', 'create'])

// Bot Discord : voir les salons (1024), envoyer des messages (2048), @here (131072), et ses commandes /
const DISCORD_INVITE = 'https://discord.com/oauth2/authorize?client_id=531898253210550281&scope=bot+applications.commands&permissions=134144'
const HOOKS = {
  Discord: {
    desc: 'Les notifications de la coterie arrivent dans un salon Discord, et la commande /sciz permet d\'interroger SCIZ.',
    // On copie le jeton seul : une commande « /sciz register … » collée d'un bloc partirait
    // comme un message ordinaire, visible de tout le salon.
    steps: ['Invitez le bot SCIZ sur votre serveur.', 'Copiez le jeton.', 'Dans le salon choisi, tapez /sciz register et collez le jeton dans le champ « jeton ».'],
    copyLabel: 'Copier le jeton',
    copy: (jwt) => jwt,
  },
  Miaou: {
    desc: 'Les notifications de la coterie arrivent dans un salon Miaou.',
    steps: ['Copiez la commande d\'enregistrement.', 'Collez-la dans le salon Miaou choisi.'],
    copyLabel: 'Copier la commande',
    copy: (jwt) => '!!sciz register ' + jwt,
  },
}

const loaded = ref(false)
const tab = ref('general')
const busy = ref(null)
const partages = reactive({ admins: [], users: [], pending: [] })
const inviteSel = ref(null)
const inviteSearch = ref('')
const invitable = ref([])
const invitableLoading = ref(false)
const draft = reactive({ nom: '', blason_uri: '', desc: '' })
const savedIdentity = ref('')
const excludeTarget = ref(null)
const regenHook = ref(null)
const couleurs = ref(false)
const leaveDialog = ref(false)
const deleteDialog = ref(false)

const members = computed(() => [...partages.admins, ...partages.users])
const memberCount = computed(() => members.value.length)
const inviteCount = computed(() => partages.pending.length)
const mine = computed(() => [...partages.admins, ...partages.users, ...partages.pending].find((m) => m.partage.user_id === session.user.id) || null)
const isAdmin = computed(() => !props.coterie.grouped || (!!mine.value && mine.value.partage.admin && !mine.value.partage.pending))
// Hangouts n'existe plus : on ne le propose pas
const hooks = computed(() => (props.coterie.hooks || []).filter((h) => HOOKS[h.type] || h.type === 'Mountyzilla'))   // Mountyzilla : l'extension du jeu, à filtrer mais sans jeton
// Mon filtre : seulement si je partage mes événements (coterie privée : s'il y a des intégrations)
const showMineFilters = computed(() => !!mine.value && (props.coterie.grouped ? mine.value.partage.sharingEvents : hooks.value.length > 0))
// Les admins règlent le filtre de la coterie même s'ils ne partagent pas leurs propres événements
const showFiltersTab = computed(() => showMineFilters.value || (props.coterie.grouped && isAdmin.value))
watch(showFiltersTab, (v) => { if (!v && tab.value === 'filtres') tab.value = 'general' })
watch(isAdmin, (v) => { if (!v && tab.value === 'messages') tab.value = 'general' })

const invitableFiltered = computed(() => {
  const pending = new Set(partages.pending.map((p) => p.partage.user_id))
  return invitable.value.filter((u) => !pending.has(u.id))
})
const identity = () => JSON.stringify({ nom: draft.nom.trim(), blason_uri: draft.blason_uri.trim(), desc: draft.desc.trim() })

async function fetchPartages () {
  const res = await getPartages(props.coterie.id)
  partages.admins = res.admins || []
  partages.users = res.users || []
  partages.pending = res.pending || []
}

async function init () {
  loaded.value = false
  inviteSel.value = null
  Object.assign(draft, { nom: props.coterie.nom || '', blason_uri: props.coterie.blason_uri || '', desc: props.coterie.desc || '' })
  savedIdentity.value = identity()
  try { await fetchPartages() } catch (e) { notify.error(e.message) }
  loaded.value = true
}

watch(() => props.coterie.id, () => { tab.value = 'general'; invitable.value = []; init() }, { immediate: true })

// Enregistrement immédiat : une modification partielle de la coterie (le serveur
// n'applique que ce qui est fourni), puis relecture des partages.
const NO_CHANGE = () => ({ admins: [], users: [], pending: [], toExpire: [], pendingToAdd: [] })
async function persist (key, data, message) {
  busy.value = key
  try {
    await setGroup(props.coterie.id, data)
    notify.success(message)
    return true
  } catch (e) {
    notify.error(e.message)
    return false
  } finally {
    busy.value = null
    try { await fetchPartages() } catch { /* l'erreur a déjà été signalée */ }
  }
}

// Identité : à la sortie d'un champ, ou après une pause de saisie
let identityTimer = null
watch(draft, () => {
  clearTimeout(identityTimer)
  identityTimer = setTimeout(saveIdentity, 1200)
})
async function saveIdentity () {
  clearTimeout(identityTimer)
  if (!isAdmin.value || !loaded.value || identity() === savedIdentity.value) return
  if (!draft.nom.trim()) { notify.error('Le nom de la coterie ne peut pas être vide'); return }
  const snap = identity()
  const ok = await persist('identity', {
    nom: draft.nom.trim(),
    blason_uri: draft.blason_uri.trim() || null,
    desc: draft.desc.trim() || null,
  }, 'Coterie enregistrée')
  if (ok) { savedIdentity.value = snap; emit('changed') }
}

const SHARE_LABELS = { sharingEvents: 'Partage des événements', sharingProfile: 'Partage du profil', sharingView: 'Partage de la vue', sharingInventaire: "Partage de l'inventaire", sharingInventaireGuilde: "Partage de l'inventaire de guilde", hookPropagation: 'Diffusion par les intégrations' }
async function saveMine (key, value) {
  const m = mine.value
  if (!m) return
  m.partage[key] = value
  const list = m.partage.admin ? 'admins' : 'users'
  await persist('mine', { partages: { ...NO_CHANGE(), [list]: [m] } }, `${SHARE_LABELS[key]} ${value ? 'activé' : 'désactivé'}`)
}

// Les clics rapides s'enregistrent l'un après l'autre : deux envois simultanés pouvaient arriver dans le désordre
let filterQueue = Promise.resolve()
const queued = (job) => (filterQueue = filterQueue.then(job, job))
function saveMineFilters (filtres) {
  const m = mine.value
  if (!m) return
  m.partage.filtres = filtres
  const list = m.partage.admin ? 'admins' : 'users'
  const data = { partages: { ...NO_CHANGE(), [list]: [{ ...m, partage: { ...m.partage } }] } }
  return queued(() => persist('mine', data, 'Filtres enregistrés'))
}
const coterieFiltres = ref(null)
watch(() => props.coterie, (c) => { coterieFiltres.value = c.filtres || null }, { immediate: true })
function saveCoterieFilters (filtres) {
  coterieFiltres.value = filtres
  return queued(async () => { if (await persist('filtres', { filtres }, 'Filtres de la coterie enregistrés')) emit('changed') })
}

// Messages automatiques de SCIZ : absent = activé
const messages = ref({})
let enCours = 0   // enregistrements en attente : un rechargement en retard ne doit pas remettre un ancien réglage
const relitMessages = () => { if (!enCours) messages.value = { ...(props.coterie.messages || {}) } }
watch(() => props.coterie, relitMessages, { immediate: true })
// Alertes : mêmes clés et bornes que modules/alertes.py ; absente = active, false = coupée, sinon true ou son seuil. « seuil » : valeur de départ
const MESSAGES = [
  { cle: 'calendrier', icon: mdiCalendarStarOutline, titre: 'Calendrier', texte: 'À minuit, les jours particuliers : Mundidey, nouveau cycle, Sainte Malchance, Z\'nits et fêtes.' },
  { cle: 'frappe_troll', icon: mdiSwordCross, titre: 'Frappe d\'un trõll hors coterie', texte: 'Un membre est attaqué par un trõll qui n\'est pas dans la coterie, même s\'il esquive.' },
  { cle: 'frappe_mythique', icon: mdiSkullOutline, titre: 'Frappe d\'un mythique', texte: 'Un membre est attaqué par un monstre Mythique.' },
  { cle: 'attaque_suivant', icon: mdiPaw, titre: 'Attaque d\'un suivant', texte: 'Le suivant d\'un membre est attaqué.' },
  { cle: 'malus_pv', icon: mdiWaterOutline, titre: 'Grosse perte de PV', texte: 'Un membre perd beaucoup de PV d\'un coup (frappe, piège…), ou va en perdre beaucoup à sa prochaine activation (venin, mortification…).', seuil: 50, max: 999, avant: 'Plus de', unite: 'PV' },
  { cle: 'pv_bas', icon: mdiHeartBroken, titre: 'PV bas d\'un membre', texte: 'Un membre passe sous le seuil. Une seule alerte tant qu\'il n\'est pas remonté au-dessus.', seuil: 30, max: 99, avant: 'Moins de', unite: '% de ses PV' },
  { cle: 'blessure', icon: mdiTarget, titre: 'Cible bien blessée', texte: 'Un monstre ou un trõll hors coterie passe le seuil de blessure, vu par une frappe, une CdM ou une AA. Une seule alerte tant qu\'il n\'est pas repassé en dessous. Après une frappe, c\'est une estimation : il faut une CdM ou une AA de la coterie.', seuil: 70, max: 99, avant: 'Blessé à plus de', unite: '%' },
]
const actif = (a) => messages.value[a.cle] !== false
// Seuil : gardé dans « seuils » quand l'alerte est coupée, pour pouvoir le régler avant de l'activer
const seuil = (a) => messages.value[a.cle] || messages.value.seuils?.[a.cle] || a.seuil
function saveSeuil (a, champ) {
  const v = Math.min(a.max, Math.max(1, Math.round(Number(champ.value)) || a.seuil))
  champ.value = v
  if (v === seuil(a)) return
  return enregistreMessages({ ...messages.value, seuils: { ...messages.value.seuils, [a.cle]: v }, ...(actif(a) ? { [a.cle]: v } : {}) }, `${a.titre} : seuil ${v}`)
}
// Second seuil de « Grosse perte de PV » : en % des PV max
const PCT = 25
function savePct (champ) {
  const v = Math.min(99, Math.max(1, Math.round(Number(champ.value)) || PCT))
  champ.value = v
  if (v !== (messages.value.malus_pct || PCT)) return enregistreMessages({ ...messages.value, malus_pct: v }, `Grosse perte de PV : seuil ${v} %`)
}
function saveMessage (a, oui) {
  const m = { ...messages.value, [a.cle]: oui && (a.seuil ? seuil(a) : true) }
  if (a.seuil && !oui) m.seuils = { ...m.seuils, [a.cle]: seuil(a) }
  return enregistreMessages(m, `${a.titre} : ${oui ? 'activé' : 'coupé'}`)
}
// @everyone : décoché par défaut, on garde la liste des messages cochés
const avecEveryone = () => messages.value.avec_everyone || []
const everyone = (a) => avecEveryone().includes(a.cle)
function saveEveryone (a, oui) {
  const liste = avecEveryone().filter((k) => k !== a.cle)
  return enregistreMessages({ ...messages.value, avec_everyone: oui ? [...liste, a.cle] : liste }, `${a.titre} : ${oui ? 'avec' : 'sans'} @everyone`)
}
function enregistreMessages (m, texte) {
  messages.value = m
  const data = { messages: { ...m } }
  enCours++
  return queued(async () => {
    const ok = await persist('messages', data, texte)
    enCours--
    if (ok) emit('changed')
    else relitMessages()
  })
}

function canManage (m) { return isAdmin.value && props.coterie.grouped }
async function togglePropagation (m) {
  const value = !m.partage.hookPropagation
  const list = m.partage.admin ? 'admins' : 'users'
  await persist('member', { partages: { ...NO_CHANGE(), [list]: [{ ...m, partage: { ...m.partage, hookPropagation: value } }] } },
    value ? `Les événements de ${m.nom} sont diffusés` : `Les événements de ${m.nom} ne sont plus diffusés`)
}
// Rafraîchir le profil ou la vue d'un membre (admins) ; le bouton attend une minute après un appel
const depasse = ref(null)
const cible = ref(null)
watch(members, (l) => { if (cible.value) cible.value = l.find((m) => m.partage.user_id === cible.value.partage.user_id) || null })
const dyn = (m) => `Appels dynamiques en 24 h : ${m.appels.dyn24 || 0}, pour une limite de ${m.appels.limite}`
const recents = reactive({})
const quand = (w) => (w ? formatDateTime(w).replace(/\/\d{4} (\d+:\d+):\d+/, ' $1') : 'jamais')
const attente = (m, script) => !!recents[m.partage.user_id + script]
async function appelle (m, script, force = false) {
  const cle = m.partage.user_id + script
  busy.value = 'appel' + cle
  try {
    const r = await appelMembre(props.coterie.id, m.partage.user_id, script, force)
    depasse.value = null
    m.appels = { ...m.appels, dyn24: r.dyn24, [script]: r.quand }
    notify.success(r.message)
    recents[cle] = true
    setTimeout(() => { delete recents[cle] }, 60000)
  } catch (e) {
    if (e.status === 409 && e.data?.depasse) depasse.value = { m, script, message: e.message, faits: e.data.faits, permis: e.data.permis }
    else { depasse.value = null; notify.error(e.message) }
  } finally { busy.value = null }
}
async function promote (m) {
  await persist('member', { partages: { ...NO_CHANGE(), admins: [{ ...m, partage: { ...m.partage, admin: true } }] } }, `${m.nom} est administrateur`)
}
async function demote (m) {
  if (partages.admins.length <= 1) return
  await persist('member', { partages: { ...NO_CHANGE(), users: [{ ...m, partage: { ...m.partage, admin: false } }] } }, `${m.nom} n'est plus administrateur`)
}
async function exclude (m) {
  if (!m) return
  const ok = await persist('exclude', { partages: { ...NO_CHANGE(), toExpire: [m.partage.user_id] } }, `${m.nom} a été exclu de la coterie`)
  if (ok) { excludeTarget.value = null; emit('changed') }
}
async function invite (id) {
  if (!id) return
  const u = invitable.value.find((x) => x.id === id)
  await persist('invite', { partages: { ...NO_CHANGE(), pendingToAdd: [id] } }, `Invitation envoyée à ${u ? u.nom : 'n° ' + id}`)
  await nextTick()
  inviteSel.value = null
  inviteSearch.value = ''
}
async function cancelInvite (p) {
  await persist('cancel' + p.partage.user_id, { partages: { ...NO_CHANGE(), toExpire: [p.partage.user_id] } }, `Invitation de ${p.nom} annulée`)
}

async function loadInvitable () {
  if (invitable.value.length || invitableLoading.value) return
  invitableLoading.value = true
  try { invitable.value = await getInvitableUsers(props.coterie.id) } catch (e) { notify.error(e.message) } finally { invitableLoading.value = false }
}
function trollFilter (value, query, item) {
  const q = (query || '').toLowerCase()
  const raw = item.raw || item
  return raw.nom.toLowerCase().includes(q) || String(raw.id).includes(q)
}

// Notifications desktop ; serveur pas prêt : la carte ne s'affiche pas
chargeDesktop().catch(() => {})
const surDesktop = computed(() => desktop.coteries.includes(props.coterie.id))
const mesCoteries = computed(() => allMemberCoteries().map((c) => c.id).filter((id) => id > 0))
async function changeDesktop (coteries) {
  busy.value = 'desktop'
  try {
    await regleDesktop(coteries)
    notify.success(surDesktop.value ? 'Notifications desktop activées' : 'Notifications desktop désactivées')
  } catch (e) { notify.error(e.message) } finally { busy.value = null }
}

async function alertesSeules (champ) {
  const id = props.coterie.id, autres = desktop.alertes.filter((c) => c !== id)
  busy.value = 'desktop'
  try {
    await regleDesktop(desktop.coteries, champ.checked ? [...autres, id] : autres)
    notify.success(champ.checked ? 'Desktop : seulement les alertes' : 'Desktop : toutes les notifications')
  } catch (e) { champ.checked = desktop.alertes.includes(id); notify.error(e.message) } finally { busy.value = null }
}

async function essaieDesktop () {
  busy.value = 'desktop-test'
  try {
    await testeDesktop()
    notify.success('Notification envoyée. Rien ne s\'affiche ? Vérifiez les réglages de notification de votre ordinateur.')
  } catch (e) { notify.error(e.message) } finally { busy.value = null }
}

function hookStatus (h) {
  if (!h.jwt) return { text: 'Pas encore activé', cls: 'text-medium-emphasis' }
  if (h.type === 'Discord') return h.channel_id ? { text: 'Associé à un salon', cls: 'text-success' } : { text: 'Jeton prêt, en attente d\'enregistrement', cls: 'text-warning' }
  return { text: 'Jeton prêt', cls: 'text-success' }
}
function copyHook (h) {
  const conf = HOOKS[h.type]
  copyText(conf ? conf.copy(h.jwt) : h.jwt, conf && conf.copyLabel === 'Copier la commande' ? 'Commande copiée : collez-la dans le salon' : 'Jeton copié')
}

async function run (key, fn) {
  busy.value = key
  try { return await fn() } catch (e) { notify.error(e.message); return null } finally { busy.value = null }
}

async function accept () {
  await run('accept', async () => {
    const p = mine.value ? mine.value.partage : { sharingEvents: true, sharingProfile: true, sharingView: true, sharingInventaire: true, sharingInventaireGuilde: true }
    const res = await acceptInvite(props.coterie.id, { sharingEvents: p.sharingEvents, sharingProfile: p.sharingProfile, sharingView: p.sharingView, sharingInventaire: p.sharingInventaire ?? true, sharingInventaireGuilde: p.sharingInventaireGuilde ?? true })
    notify.success(res.message || 'Invitation acceptée')
    emit('changed', props.coterie.id)
  })
}
async function decline () {
  await run('decline', async () => {
    const res = await declineInvite(props.coterie.id)
    notify.success(res.message || 'Invitation déclinée')
    emit('gone')
  })
}
async function leave () {
  await run('leave', async () => {
    const res = await deleteOwnShare(props.coterie.id)
    notify.success(res.message || 'Vous avez quitté la coterie')
    leaveDialog.value = false
    emit('gone')
  })
}
async function remove () {
  await run('delete', async () => {
    const res = await deleteGroup(props.coterie.id)
    notify.success(res.message || 'Coterie supprimée')
    deleteDialog.value = false
    emit('gone')
  })
}
async function renew (h, isRegen = false) {
  if (!h) return
  await run('hook' + h.id, async () => {
    const res = await renewHook(h.id)
    notify.success(isRegen ? 'Nouveau jeton généré' : (res.message || 'Jeton généré'))
    regenHook.value = null
    emit('changed', props.coterie.id)
  })
}
</script>

<style scoped>
.message { padding: 10px 0; border-top: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.message-nom { display: flex; align-items: center; gap: 10px; cursor: pointer; }
.message-icone { opacity: 0.6; }
.message.on .message-icone { color: rgb(var(--v-theme-primary)); opacity: 1; }
.message-reglages { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 20px; padding: 6px 0 0 77px; }
.message-reglages label { display: flex; align-items: center; gap: 6px; cursor: pointer; }
.message-reglages input[type=number] { width: 60px; padding: 2px 6px; border-radius: 6px; border: thin solid rgba(var(--v-border-color), 0.4); color: inherit; background: transparent; }
.message-reglages input[type=checkbox] { margin: 0; width: 15px; height: 15px; accent-color: rgb(var(--v-theme-primary)); }
.bascule { appearance: none; flex: 0 0 auto; width: 30px; height: 17px; border-radius: 9px; background: rgba(var(--v-theme-on-surface), 0.3); position: relative; cursor: pointer; transition: background-color 0.15s; }
.bascule::after { content: ''; position: absolute; top: 2px; left: 2px; width: 13px; height: 13px; border-radius: 50%; background: #fff; transition: left 0.15s; }
.bascule:checked { background: rgb(var(--v-theme-primary)); }
.bascule:checked::after { left: 15px; }
.bascule:focus-visible { outline: 2px solid rgb(var(--v-theme-primary)); outline-offset: 2px; }
.detail-head { display: flex; align-items: center; gap: 16px; margin-bottom: 20px; }
.detail-title { font-size: 1.5rem; font-weight: 750; line-height: 1.2; word-break: break-word; }
.min-w-0 { min-width: 0; }
.invite-card { border-color: rgba(var(--v-theme-info), 0.4) !important; background: rgba(var(--v-theme-info), 0.05); }
.tabs { border-bottom: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.identity { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 16px; }
.identity-full { grid-column: 1 / -1; }
.share-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }
.danger { border-color: rgba(var(--v-theme-error), 0.5) !important; }
.cible { max-width: 320px; min-width: 220px; }
.member + .member { border-top: thin solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.members :deep(.v-list-item) { padding-top: 10px; padding-bottom: 10px; }
.hooks { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 16px; }
.hook { display: flex; flex-direction: column; }
.hook-logo { width: 36px; height: 36px; object-fit: contain; }
.hook-desc { margin-bottom: 8px; }
.steps { padding-left: 20px; opacity: 0.85; }
.steps li { margin: 2px 0; }
@media (max-width: 599px) {
  .identity { grid-template-columns: 1fr; }
  .detail-head { gap: 12px; }
  .detail-title { font-size: 1.25rem; }
}
</style>
