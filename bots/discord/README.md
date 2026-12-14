# Bot Discord pour SCIZ

Envoie dans un canal Discord les événements d'une coterie SCIZ (toutes les 5 secondes)
et répond aux requêtes `!sciz ...`.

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

- `!sciz ping` : test.
- `!sciz register <jeton>` : associe au canal le hook Discord dont c'est le jeton (page Hooks de SCIZ).
- `!sciz unregister` : dissocie tous les hooks associés au canal.
- `!sciz <requête>` : requête SCIZ pour chaque coterie associée au canal.
