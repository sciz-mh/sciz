# Bot Discord pour SCIZ

Envoie dans un canal Discord les événements d'une coterie SCIZ (toutes les 5 secondes)
et répond aux commandes `/sciz ...` (commandes slash uniquement).

Le bot lit directement la base SCIZ et réutilise le code de SCIZ (`/sciz/modules`, `/sciz/classes`).

# Configurer le bot

- `sciz_discord.yaml` (modèle : `sciz_discord.sample.yaml`) : token Discord.
  Ce fichier contient le token : il ne doit être lisible que par le compte qui lance le bot.
- `../../confs/sciz_main.yaml` : configuration SCIZ (base de données, secret JWT).
- Les autres réglages sont les constantes en tête de `sciz_bot_discord.py`.

# Lancer le bot

En production, il est lancé par supervisor (`/etc/supervisor/conf.d/sciz_discord_bot.conf`),
logs dans `/sciz/logs/sciz_discord.log`.

À la main, depuis ce dossier :

```
pip3 install -r requirements.txt
PYTHONPATH=/sciz python3 sciz_bot_discord.py
```

# Commandes

Commandes `/` (synchronisées avec Discord au démarrage du bot ; la première fois,
elles peuvent mettre jusqu'à une heure à apparaître sur tous les serveurs) :

Les réponses ne sont visibles que par l'auteur de la commande. Un bouton « Partager au salon » (14 minutes) les republie pour tous.

- `/sciz register jeton:` : associe au salon le hook Discord dont c'est le jeton
  (sciz.fr > Coteries > Intégrations). Sans bouton de partage ; le salon reçoit une annonce.
  Si la coterie avait déjà un salon, l'ancien est prévenu du changement et de son auteur.
- `/sciz unregister` : dissocie tous les hooks associés au salon. Réservé aux membres
  qui ont la permission « Gérer les salons ». Réponse visible par tout le salon.
- `/sciz bestiaire monstre:` : fiche consolidée d'un monstre à partir des CdM partagées, avec
  auto-complétion du nom (« Nom [Âge] »). Fonctionne dans tout salon, sans coterie associée.
- `/sciz troll troll:` : fiche d'un trõll connu de la coterie du salon (profil, état, fatigue, bonus/malus et PV à venir, caractéristiques,
  tour, compétences et sorts), avec auto-complétion par nom ou numéro. Sources, coterie par
  coterie (jamais les données recopiées depuis d'autres coteries) :
  - profil (script public) : si le trõll est membre et partage « Mon profil » ; ses valeurs font
    foi, même face à une AA plus récente ;
  - sinon, la dernière AA faite sur lui par un membre qui partage ses événements ;
  - position : la plus récente vue par un membre qui partage sa vue, depuis le début de son partage.
- `/sciz echos` : les échos (consignes des admins, page Échos de sciz.fr) de la coterie du salon, par priorité. Un trõll cité avec @ devient une mention s'il a lié son compte (et prévient au partage). Compte lié :
  ceux adressés à ses trõlls en plus des publics, et ils passent en « lu ». Sinon : seulement les publics.
- `/sciz link code:` : lie le compte Discord à un trõll, avec le code de sciz.fr > Profil (10 minutes). Plusieurs trõlls possibles.
  Le Profil règle quand SCIZ mentionne le compte (`<@…>`) avec une notification : rien, ses alertes (au départ), ce qu'il subit, tous ses événements.
- `/sciz mundidey` : prochain Mundidey (mois, cycle, date) et jours restants (`modules/calendrier.py`).
- Calendrier : à minuit (heure de Paris), un message dans chaque salon Discord inscrit et chaque salle Miaou
  (poussé comme les notifications, sans icône), les jours particuliers
  (Mundidey, nouveau cycle, Sainte Malchance, Z'nits, fêtes), avec l'icône du jour (`icones/jour-*.png`,
  rendues par `web/front/scripts/icones-jours.py` et `.mjs`). Une fois par salon et par jour (noté dans
  `tmp/calendrier.json`) ; activé par défaut, coupé par un admin dans l'onglet « Messages SCIZ » de la coterie.
- **Couleurs** (`modules/couleurs.py`) : couleur du bandeau selon le type d'événement, épées ou bouclier selon que
  la coterie agit ou est visée. Texte pour les joueurs : `web/front/src/components/CouleursDialog.vue`, à garder d'accord.
- **Alertes** (`modules/alertes.py`) : une carte ajoutée sous la notification d'un combat, d'une CdM, d'une AA ou d'une DLA ; activées par défaut, réglées dans le même
  onglet. Aussi envoyées à Miaou (`Hook.trigger`), dans le message de la notification.
- `@everyone` (`@room` sur Miaou) : une case par alerte et pour le calendrier, décochée par défaut. Sur Discord, il faut le droit « Mentionner @everyone, @here et tous les rôles ».
- `/sciz dla`, `/sciz pv`, `/sciz status` : état des membres qui partagent leur profil. Les DLA
  dépassées depuis plus d'un tour et les profils trop anciens sont seulement nommés en bas.
  - `/sciz dla` : qui peut jouer. PA jouables (« PA 4+6 » si la DLA est passée : PA restants plus les 6
    de l'activation), DLA et suivante estimée ; du plus grand nombre de PA jouables au plus petit,
    puis par DLA.
  - `/sciz pv` : PV actuels et total, régénération (« REG 10D3 +5 » : dés, plus les bonus de l'équipement
    et des BM), perte de PV due aux BM, et PV estimés à la réactivation (pire et meilleur cas). Seuls
    comptent les BM qui ont encore au moins 1 tour, avec le décumul recalculé (pouvoirs de monstres compris). Les PV au-delà du maximum (soin) amortissent les
    pertes, puis sont ramenés au maximum. Pastille verte, jaune, orange sous 50 %, rouge sous 25 %,
    noire si le pire cas tue. Puis, s'il y a une perte de PV ou un malus de REG, les 5 réactivations
    suivantes, décumul recalculé, seulement si elles font perdre des PV (« T+2 PV -58 ») ou si la
    régénération estimée y serait négative (« T+3 REG 5D3 -14 »), et seulement ce qui est en cause. Les membres au maximum, qui le restent après la réactivation et ne perdront pas
    de PV ensuite, sont regroupés sous « Full ».
  - `/sciz status` : état (invisible, en course…), concentration, fatigue, puis malus nets : bonus et malus
    de l'équipement et des BM compensés, caractéristique par caractéristique (RM et MM : BM seuls),
    malus en dés compris ; « → » ceux du prochain tour, s'il en reste et qu'ils changent.
- `/sciz mob monstre: [evenements:]` : fiche d'un monstre d'après ce que sait la coterie du salon.
- `/sciz debug` : seulement les soucis des membres (`modules/sante.py`) : pas de mail depuis 2 jours, pas de mot de passe
  d'application, appels MountyHall refusés, à 0 ou en échec, partage (événements, profil, vue) ou diffusion coupés.
- `/sciz recap qui:` : PV restants estimés d'un trõll ou d'un monstre (`modules/recap.py`), sur 7 jours d'événements
  de la coterie : frappes et soins des membres, CdM et AA pour recaler (blessure ±5 %), régénération (D3 de la CdM ou
  de l'AA, moins les malus de REG des mails, jamais négative) à chaque activation. Activation : un déplacement vu ou une
  action de la cible sur un membre, au moins une durée de tour minimale après la précédente (12 h pour un trõll hors
  coterie). Seules ces réactivations sont listées, pas les actions de la cible. Trõll membre qui partage son profil :
  sa ligne de `/sciz pv`. Frappes hors coterie inconnues.
  Si un coup non mortel mène à 0 PV et que le temps écoulé permet une réactivation non vue, elle est ajoutée
  (« Réactivation supposée »), le moins de fois possible.
- `/sciz event qui: [filtre:] [nombre:]` : derniers événements d'un trõll ou d'un monstre, vus par
  la coterie du salon (mêmes règles que les notifications, 90 derniers jours). Auto-complétion par
  nom ou numéro, en commençant par les trõlls et monstres des derniers événements de la coterie.
  5 événements par défaut, 15 au plus ; `filtre` ne garde que ceux qui contiennent chacun de ses mots.
- `/sciz ping` : test.

Le lien d'invitation doit inclure le scope `applications.commands` :
`https://discord.com/oauth2/authorize?client_id=531898253210550281&scope=bot+applications.commands&permissions=134144`.
Un serveur qui ne voit pas les commandes `/` doit réinviter le bot avec ce lien
(sans le retirer : les salons associés sont conservés).

Les anciennes commandes `!sciz` ont été retirées. Le bot ne lit plus le contenu des messages :
l'intention privilégiée « Message Content » peut être désactivée dans le portail développeur Discord
(Bot > Privileged Gateway Intents).
