![SCIZ LOGO](web/front/src/assets/images/logo.png)

[![Chat on Miaou](https://miaou.dystroy.org/static/shields/room-fr.svg?v=1)](https://miaou.dystroy.org/2603?SCIZ)

# Système de Chauve-souris Interdimensionnel pour Zhumains

Une interface tactique pour jouer en groupe à [Mountyhall](https://www.mountyhall.com).

# Fonctionnalités principales

* Décomposition analytique des courriels de notification du jeu transférés par les joueurs
* Consolidation éventuelle et croisement avec les données disponibles publiquement
* Génération de notifications sur évènements
* Moteur de requêtage des informations collectées et générées
* Plugins : Miaou, Discord, extension MountyHall
* Interface Zhumain Machine

# Installation
Il n'existe actuellement qu'une seule version officielle de SCIZ.
Si vous souhaitez installer votre propre instance, contactez-moi.

# Usage

Consultez [Mountypedia](http://mountypedia.mountyhall.com/Outils/SCIZ)

## Extension MountyHall

`web/front/public/sciz.js`, servie à l'adresse stable `https://www.sciz.fr/sciz.js`, affiche dans le jeu ce que la coterie sait (« Ma Vue », carte, événements, fiches). Elle utilise les routes `/api/extension/*`, en lecture seule (sauf la réponse à une invitation), avec un jeton obtenu par la connexion MountyHall. Test : `node web/front/src/lib/extension.test.js`. `sciz.js` est la version que MountyHall charge pour tous les joueurs : le travail se fait dans `sciz.dev.js` (servi à `/sciz.dev.js`), recopié dans `sciz.js` avec un nouveau numéro (+0.01) à chaque mise en production.

Un autre script peut savoir quand elle a fini : `<html>` porte `data-sciz-etat` (`en-cours` ou `fini`, absent si SCIZ n'agit pas sur la page), et `document` reçoit l'événement `sciz:fini` à chaque passage à `fini`. Il peut arriver plusieurs fois : SCIZ se réaffiche si un tableau change. « Fini » vaut aussi quand SCIZ n'a rien à montrer (non connecté, masqué, injoignable).

```js
const pret = () => { /* SCIZ a tout affiché */ }
if (document.documentElement.dataset.scizEtat === 'fini') pret()
document.addEventListener('sciz:fini', pret)
```
