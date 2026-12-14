# Bot Discord pour SCIZ

Envoie dans un canal Discord les événements d'une coterie SCIZ (toutes les 5 secondes)
et répond aux commandes `/sciz ...`.

Le bot lit directement la base SCIZ et réutilise le code de SCIZ (`/sciz/modules`, `/sciz/classes`).

# Configurer le bot

- `sciz_discord.yaml` (modèle : `sciz_discord.sample.yaml`) : token Discord et préfixe des commandes.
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

- `/sciz register jeton:` : associe au salon le hook Discord dont c'est le jeton
  (sciz.fr > Coteries > Intégrations). Réponse visible seulement par l'auteur.
- `/sciz unregister` : dissocie tous les hooks associés au salon. Réservé aux membres
  qui ont la permission « Gérer les salons ».
- `/sciz bestiaire monstre:` : fiche consolidée d'un monstre à partir des CdM partagées, avec
  auto-complétion du nom (« Nom [Âge] »). Fonctionne dans tout salon, sans coterie associée.
- `/sciz ping` : test.

Le lien d'invitation doit inclure le scope `applications.commands` :
`https://discord.com/oauth2/authorize?client_id=531898253210550281&scope=bot+applications.commands&permissions=3072`.
Un serveur qui ne voit pas les commandes `/` doit réinviter le bot avec ce lien
(sans le retirer : les salons associés sont conservés).

Anciennes commandes, gardées pendant la transition : `!sciz ping`, `!sciz register <jeton>`,
`!sciz unregister`, `!sciz <requête>` (les requêtes n'existent qu'en commande `!`). Elles affichent une fois par salon un message invitant
à passer aux commandes `/`. Quand elles seront retirées, l'intention privilégiée
« Message Content » ne sera plus nécessaire (`intents.message_content` dans le code,
et le réglage correspondant dans le portail développeur Discord).
