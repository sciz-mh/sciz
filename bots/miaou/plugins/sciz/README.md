# Plugin Miaou pour SCIZ

Un plugin Miaou permettant de récupérer les notifications de SCIZ dans une salle, et d'interroger SCIZ avec `!!sciz`.
 
# Installation

  * Installer [Miaou](https://github.com/Canop/miaou/blob/master/installation.md)
  * [Ajouter le plugin](https://github.com/Canop/miaou/tree/master/plugins/README.md) SCIZ à votre instance Miaou
  * [Configurer le plugin SCIZ](https://github.com/sciz-mh/sciz/wiki/3.2-Miaou)

Copier ce dossier dans `plugins/sciz` de Miaou, reconstruire ses fichiers (`client-scripts` est nouveau) et le redémarrer.
Pas de nouvelle table ni de réglage. Les salles déjà reliées le restent.

# Commandes

Le plugin envoie à sciz.fr (`/api/hook/request`) ce qui suit `!!sciz`, et montre la réponse à son seul auteur, avec un
bouton « Partager au salon ». Les commandes sont celles du bot Discord (`modules/commandes.py`), mises en forme par
`modules/miaou.py` : `!!sciz aide` en donne la liste. `register` et `unregister` sont traités par le plugin lui-même.

Les commandes et les noms de trolls et de monstres sont proposés pendant la frappe (`/api/hook/noms`).

# Échos privés et mentions

Le joueur est reconnu par son troll, authentifié dans son profil Miaou par le plugin MountyHall.

  * `!!sciz echos` lui montre aussi ses échos privés. Ils arrivent par `/sciz-webhook`, jamais en réponse à la demande :
    le jeton d'une salle est connu de toute la coterie.
  * La préférence « SCIZ : me mentionner » règle quand les notifications le mentionnent (jamais, par défaut).
