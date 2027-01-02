// ==UserScript==
// @name        SCIZ (dev)
// @namespace   https://www.sciz.fr
// @description Ce que votre coterie sait, affiché dans MountyHall
// @version     1.03
// @match       https://games.mountyhall.com/mountyhall/MH_Play/Play_vue*
// @match       https://games.mountyhall.com/mountyhall/MH_Play/Play_evenement.php*
// @match       https://games.mountyhall.com/mountyhall/MH_Play/Play_news.php*
// @match       https://games.mountyhall.com/mountyhall/View/MonsterView.php*
// @match       https://games.mountyhall.com/mountyhall/View/PJView_Events.php*
// @match       https://games.mountyhall.com/mountyhall/View/TresorHistory.php*
// @match       https://smartphone.mountyhall.com/mountyhall/MH_Play/Play_vue*
// @match       https://smartphone.mountyhall.com/mountyhall/MH_Play/Play_evenement.php*
// @match       https://smartphone.mountyhall.com/mountyhall/MH_Play/Play_news.php*
// @match       https://smartphone.mountyhall.com/mountyhall/View/MonsterView.php*
// @match       https://smartphone.mountyhall.com/mountyhall/View/PJView_Events.php*
// @match       https://smartphone.mountyhall.com/mountyhall/View/TresorHistory.php*
// @match       https://mhp.mh.raistlin.fr/mountyhall/MH_Play/Play_vue*
// @match       https://mhp.mh.raistlin.fr/mountyhall/MH_Play/Play_evenement.php*
// @match       https://mhp.mh.raistlin.fr/mountyhall/MH_Play/Play_news.php*
// @match       https://mhp.mh.raistlin.fr/mountyhall/View/MonsterView.php*
// @match       https://mhp.mh.raistlin.fr/mountyhall/View/PJView_Events.php*
// @match       https://mhp.mh.raistlin.fr/mountyhall/View/TresorHistory.php*
// @match       https://mh2.mh.raistlin.fr/mountyhall/MH_Play/Play_vue*
// @match       https://mh2.mh.raistlin.fr/mountyhall/MH_Play/Play_evenement.php*
// @match       https://mh2.mh.raistlin.fr/mountyhall/MH_Play/Play_news.php*
// @match       https://mh2.mh.raistlin.fr/mountyhall/View/MonsterView.php*
// @match       https://mh2.mh.raistlin.fr/mountyhall/View/PJView_Events.php*
// @match       https://mh2.mh.raistlin.fr/mountyhall/View/TresorHistory.php*
// @grant       none
// ==/UserScript==
/* SCIZ dans MountyHall : ce que votre coterie sait, affiché dans « Ma Vue », vos événements et les fiches.
* Extension du jeu, servie par https://www.sciz.fr/sciz.js | Licence MIT | https://github.com/sciz-mh/sciz
*
* Ce script lit la page et ajoute des informations. Il n'envoie rien au jeu et ne déclenche aucune action.
* Tout ce qu'il ajoute dans une case est dans un « shadow DOM » : les autres extensions (Mountyzilla...)
* ne le voient pas en lisant la case, et leurs styles ne s'y appliquent pas.
*/
(function() {
	"use strict";
	const SCIZ = "https://www.sciz.fr";
	// ---------- Fonctions sans page (testées par src/lib/extension.test.js)
	const heure = (texte) => {
		const m = /(\d\d)\/(\d\d)\/(\d{4}) (\d\d):(\d\d):(\d\d)/.exec(texte || "");
		return m ? {
			texte: m[0],
			ms: Date.UTC(m[3], m[2] - 1, m[1], m[4], m[5], m[6])
		} : null;
	};
	const nomAge = (texte) => {
		const m = /^\s*(.+?)\s*\[([^\]]+)\]/.exec(texte || "");
		return m ? [m[1], m[2]] : null;
	};
	// Pouvoir « Camouflage » selon Mountypedia (page Pouvoir), et Trappeur : les seuls monstres qui peuvent être invisibles
	const peutSeCacher = (nom) => /geck['’]oo|\b(homochrome|homomorphe|planquée?|spectrale?|trappeu(r|se))(?![a-zà-ÿ])|(^|\s)[eé]thérée?(?![a-zà-ÿ])/i.test(nom || "");
	// Vu de trop loin, ou déguisé le 1er avril : le jeu cache le vrai nom (même règle que rang_nom du serveur)
	const estDeguise = (nom) => /^(Créature Floue|Poisson Rouge|(.* )?Abishaii? Rose)(?= |$)/.test(nom || "");
	// Même calcul que la colonne « Dist. » du jeu
	const distance = (a, b) => Math.max(Math.abs(a.x - b.x), Math.abs(a.y - b.y), Math.abs(a.n - b.n));
	// Rend, pour chaque ligne du jeu {ms, ids}, les événements SCIZ correspondants.
	// Au plus près dans le temps (5 s), puis selon les êtres cités ; chaque événement ne sert qu'une fois.
	// Dans une notification à plusieurs cibles, la ligne de celle que cite la ligne du jeu (le lanceur y est nommé d'abord)
	const concernee = (message, ids) => String(message).split("\n").slice(1).find((l) => l.startsWith("- ") && l.includes("(" + ids[ids.length - 1] + ")"));
	function associe(lignes, evenements) {
		const res = lignes.map(() => []);
		const paires = [];
		evenements.forEach((e, j) => {
			const t = heure(e.time);
			const ids = [
				e.att_id,
				e.def_id,
				e.mob_id,
				e.troll_id,
				e.owner_id
			].filter(Boolean);
			lignes.forEach((l, i) => {
				const dt = t ? Math.abs(t.ms - l.ms) : Infinity;
				if (dt <= 5e3) paires.push({
					i,
					j,
					dt,
					communs: ids.filter((id) => l.ids.includes(id)).length
				});
			});
		});
		paires.sort((a, b) => a.dt - b.dt || b.communs - a.communs || a.i - b.i || a.j - b.j);
		const pris = new Set();
		const prend = (p) => {
			pris.add(p.j);
			res[p.i].push(evenements[p.j]);
		};
		for (const p of paires) if (!pris.has(p.j) && !res[p.i].length) prend(p);
		// Plusieurs événements SCIZ pour une seule ligne du jeu à la même seconde
		for (const p of paires) if (!pris.has(p.j) && p.dt <= 1e3) prend(p);
		// Effet de zone : le jeu écrit une ligne par cible, SCIZ une seule notification, à redire sur chacune
		for (const p of paires) if (!res[p.i].length && concernee(evenements[p.j].message, lignes[p.i].ids)) res[p.i].push(evenements[p.j]);
		return res;
	}
	// Comme /sciz pv et /sciz dla : « 246/260 | 14h11→23h02 | 0+6 PA » (+6 : la DLA est passée, il peut réactiver).
	// Rend [PV, le reste] ; les PV prennent la couleur de couleurPv
	const couleurPv = (t) => {
		const part = t.pdv_max ? t.pdv / t.pdv_max : null;
		return part === null ? "" : part >= .75 ? "#1f6324" : part >= .5 ? "#756000" : part >= .25 ? "#b34700" : "#c00000";
	};
	// CdM d'un monstre et bestiaire de son espèce, ligne à ligne : [[nom, CdM, bestiaire]]
	const CARACS = [
		["Niveau", "Niveau"],
		["PV", "PdV"],
		["ATT", "ATT"],
		["ESQ", "ESQ"],
		["DEG", "DEG"],
		["REG", "REG"],
		["ARM", ""],
		["ARMP", "Armure Physique"],
		["ARMM", "Armure Magique"],
		["VUE", "VUE"],
		["MM", "Maitrise Magique"],
		["RM", "RM"],
		["Attaques/tour", "Nombre d'attaque par tour"],
		["Vitesse", "Vitesse"],
		["Voit le caché", "Voit le caché"],
		["Attaque à distance", "Attaque à distance"],
		["Attaque magique", "Attaque magique"],
		["Vole", "Vole"]
	];
	function compare(mob, espece) {
		const lus = (champs) => new Map(champs.flatMap((c) => c.name === "Divers" ? c.value.split("\n").map((l) => l.split(" : ")) : [[c.name, c.value]]));
		const [a, b] = [lus(mob), lus(espece)];
		const net = (v) => (v || "").trim().replace(/^./, (l) => l.toUpperCase());
		return CARACS.map(([x, y]) => [
			x,
			net(a.get(x)),
			net(b.get(y))
		]).filter((l) => l[1] || l[2]);
	}
	// Largeur des colonnes Guilde et Race : Race a ce qu'il lui faut, Guilde se serre si le nom et ce qui le suit en ont besoin
	function largeurs(place, nom, guilde, race) {
		return {
			race,
			guilde: Math.max(Math.min(guilde, 90), Math.min(guilde, place - race - nom))
		};
	}
	function etatTroll(t, maintenant) {
		const connu = (v) => v !== null && v !== undefined;
		const res = [];
		const pv = connu(t.pdv) ? t.pdv + (t.pdv_max ? "/" + t.pdv_max : "") : "";
		const m = /^(\d\d)\/(\d\d) (\d\d):(\d\d)/.exec(t.dla || "");
		let passee = false;
		if (m) {
			// SCIZ ne donne pas l'année : la plus proche d'aujourd'hui
			const an = new Date(maintenant).getUTCFullYear();
			const ecart = [
				an - 1,
				an,
				an + 1
			].map((a) => Date.UTC(a, m[2] - 1, m[1], m[3], m[4]) - maintenant).sort((a, b) => Math.abs(a) - Math.abs(b))[0];
			const jour = Math.abs(ecart) > 864e5;
			passee = ecart <= 0 && !jour;
			const suivante = /^\d\d\/\d\d (\d\d):(\d\d)/.exec(t.dla_suivante || "");
			res.push((jour ? m[1] + "/" + m[2] + " " : "") + m[3] + "h" + m[4] + (suivante && !jour ? "→" + suivante[1] + "h" + suivante[2] : ""));
		}
		if (connu(t.pa)) res.push(t.pa + (passee ? "+6" : "") + " PA");
		return [pv, res.join(" | ")];
	}
	if (typeof document === "undefined") {
		globalThis.SCIZ_TEST = {
			heure,
			nomAge,
			distance,
			associe,
			concernee,
			couleurPv,
			etatTroll,
			compare,
			largeurs,
			peutSeCacher,
			estDeguise
		};
		return;
	}
	// ---------- Page
	const page = location.pathname.split("/").pop();
	const estVue = /^Play_vue2?\.php$/.test(page);
	const estEvenements = /^(Play_evenement|Play_news|MonsterView|PJView_Events)\.php$/.test(page);
	const estTresor = page === "TresorHistory.php";
	if (!(estVue || estEvenements || estTresor) || document.getElementById("sciz-extension")) return;
	const lit = (cle, defaut) => {
		try {
			var _JSON$parse;
			return (_JSON$parse = JSON.parse(localStorage.getItem("sciz." + cle))) !== null && _JSON$parse !== void 0 ? _JSON$parse : defaut;
		} catch {
			return defaut;
		}
	};
	const ecrit = (cle, v) => {
		try {
			localStorage.setItem("sciz." + cle, JSON.stringify(v));
		} catch {}
	};
	// Pour les autres scripts : <html data-sciz-etat="en-cours|fini">, et l'événement « sciz:fini » sur document à chaque fois que SCIZ a tout posé.
	// Dans la page, et non un objet : les gestionnaires de scripts isolent souvent les variables de chacun
	let travaux = 0;
	let attente = 0;
	function signale() {
		const etat = travaux || attente ? "en-cours" : "fini";
		const racine = document.documentElement;
		if (racine.getAttribute("data-sciz-etat") === etat) return;
		racine.setAttribute("data-sciz-etat", etat);
		if (etat === "fini") document.dispatchEvent(new Event("sciz:fini"));
	}
	const suivi = (tache) => async () => {
		travaux++;
		signale();
		try {
			return await tache();
		} finally {
			travaux--;
			signale();
		}
	};
	// Les fiches ouvertes à part ne disent pas quel trõll est joué : c'est le dernier vu
	const troll = Number(document.body.dataset.idtroll) || lit("troll", 0);
	if (Number(document.body.dataset.idtroll)) ecrit("troll", troll);
	// Double clic sur la chauve-souris : avec ou sans les ajouts de SCIZ ; sur les événements, trois états à part
	const MODES = [
		"Événements : MountyHall et SCIZ",
		"Événements : SCIZ seul",
		"Événements : MountyHall seul"
	];
	let mode = estEvenements ? lit("evenements", 0) : 0;
	let masque = estEvenements ? mode === 2 : lit("masque", false);
	let moi = null;
	let coterie = null;
	let message = "";
	let choix = false;
	const coches = new Set();
	// replaceChildren n'existe pas avant Chrome 86 et iOS 14
	const metDans = (e, ...enfants) => {
		if (e) {
			e.textContent = "";
			e.append(...enfants);
		}
	};
	function el(balise, props = {}, ...enfants) {
		const e = document.createElement(balise);
		for (const [k, v] of Object.entries(props)) k in e ? e[k] = v : e.setAttribute(k, v);
		e.append(...enfants.filter((x) => x !== null && x !== undefined && x !== ""));
		return e;
	}
	// ---------- SCIZ
	const jetons = () => lit("jetons", {});
	const identite = (jeton) => {
		try {
			return JSON.parse(atob(jeton.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))).identity;
		} catch {
			return null;
		}
	};
	const garde = (jeton) => ecrit("jetons", {
		...jetons(),
		[identite(jeton)]: jeton
	});
	const oublie = (id) => {
		const j = jetons();
		delete j[id];
		ecrit("jetons", j);
	};
	async function appel(chemin, corps, jeton = jetons()[troll]) {
		const rep = await fetch(SCIZ + chemin, {
			method: corps ? "POST" : "GET",
			headers: {
				Authorization: jeton,
				...corps ? { "Content-Type": "application/json" } : {}
			},
			body: corps ? JSON.stringify(corps) : undefined,
			credentials: "omit"
		});
		if (!rep.ok) throw Object.assign(new Error("SCIZ ne répond pas (" + rep.status + ")."), { statut: rep.status });
		return rep.json();
	}
	// Un autre trõll de la même maisonnée est déjà connecté : pas besoin de recommencer
	async function connexionMaisonnee() {
		for (const [id, jeton] of Object.entries(jetons())) {
			if (Number(id) === troll) continue;
			try {
				garde((await appel("/api/extension/troll/" + troll, {}, jeton)).jeton);
				return;
			} catch (e) {
				if (e.statut === 401) oublie(id);
			}
		}
	}
	// Sans fenêtre : le joueur est déjà connecté au jeu, qui redirige cette lecture vers SCIZ avec un code d'accès.
	// S'il faut son accord ou son mot de passe, ou s'il ne connaît pas encore SCIZ, il reste le bouton.
	async function connexionAuto() {
		const essais = lit("essais", {});
		if (Date.now() - (essais[troll] || 0) < 36e5) return;
		ecrit("essais", {
			...essais,
			[troll]: Date.now()
		});
		try {
			const { parametres } = await (await fetch(SCIZ + "/api/extension/connexion", { credentials: "omit" })).json();
			const rep = await fetch("/mountyhall/libs/oauth2/authorize.php?" + parametres);
			if (rep.ok && rep.url.startsWith(SCIZ + "/")) garde((await rep.json()).jeton);
		} catch (e) {
			console.info("SCIZ : connexion automatique impossible", e);
		}
	}
	const charge = suivi(async () => {
		var _connu$coteries$find;
		const choisie = (m) => {
			var _id, _ref;
			return (_id = (_ref = m.coteries.find((c) => c.id === lit("coteries", {})[troll]) || m.coteries[0]) === null || _ref === void 0 ? void 0 : _ref.id) !== null && _id !== void 0 ? _id : null;
		};
		message = "";
		const connu = jetons()[troll] && relit("moi." + troll);
		moi = connu || null;
		const avant = coterie = connu ? choisie(connu) : null;
		if (connu) {
			panneau();
			rafraichit();
		}
		try {
			if (troll && !jetons()[troll]) await connexionMaisonnee();
			if (troll && !jetons()[troll]) {
				await connexionAuto();
				if (!jetons()[troll]) await connexionMaisonnee();
			}
			if (jetons()[troll]) {
				moi = await appel("/api/extension/moi");
				memorise("moi." + troll, moi);
				coterie = choisie(moi);
			}
		} catch (e) {
			moi = coterie = null;
			if (e.statut === 401) {
				oublie(troll);
				message = "Votre connexion a expiré.";
			} else message = e.statut ? e.message : "SCIZ est injoignable.";
		}
		panneau();
		if (!connu) rafraichit();
		else if (coterie !== avant) change();
		else if (JSON.stringify(mesProies()) !== JSON.stringify(((_connu$coteries$find = connu.coteries.find((c) => c.id === coterie)) === null || _connu$coteries$find === void 0 ? void 0 : _connu$coteries$find.proies) || [])) rafraichit();
	});
	// Le jeu recharge la page à chaque action : les dernières réponses, gardées le temps de l'onglet, s'affichent aussitôt,
	// puis les nouvelles les remplacent. Une par genre : après un déplacement, les numéros demandés ne sont plus les mêmes.
	const MEMOIRE = 30 * 6e4;
	function memorise(cle, d, etre) {
		try {
			sessionStorage.setItem("sciz.m." + cle, JSON.stringify({
				t: Date.now(),
				etre,
				d
			}));
		} catch {
			try {
				sessionStorage.removeItem("sciz.m." + cle);
			} catch {}
		}
	}
	function relit(cle, etre) {
		try {
			const m = JSON.parse(sessionStorage.getItem("sciz.m." + cle));
			return m && m.etre === etre && Date.now() - m.t < MEMOIRE ? m.d : null;
		} catch {
			return null;
		}
	}
	const cleMemoire = (route, corps) => estTresor || ["fiche", "mail"].includes(route) ? null : [
		coterie,
		route,
		route === "vue" ? Object.keys(corps)[0] : ""
	].join(".");
	const souvenir = async (route, corps) => {
		const cle = cleMemoire(route, corps);
		return cle && relit(cle, corps.etre);
	};
	const demandes = new Map();
	let cadreAccueil = null;
	function demande(route, corps) {
		const chemin = "/api/extension/" + coterie + "/" + route;
		const cle = chemin + JSON.stringify(corps);
		if (!demandes.has(cle)) {
			const memoire = cleMemoire(route, corps);
			demandes.set(cle, appel(chemin, corps).then((d) => {
				if (memoire) memorise(memoire, d, corps.etre);
				return d;
			}).catch((e) => {
				demandes.delete(cle);
				if (moi) {
					message = e.statut === 401 ? "Votre connexion a expiré." : e.statut ? e.message : "SCIZ est injoignable.";
					panneau();
				}
				return null;
			}));
		}
		return demandes.get(cle);
	}
	// Les données de la carte (3 Mo) sont trop grosses pour sessionStorage : une réponse par genre dans le cache du navigateur, une heure au plus
	async function reserveCarte({ source, data }) {
		const { id, genre, cle, texte } = data.sciz_relit || data.sciz_garde;
		if (!["coterie", "lieux"].includes(genre)) return;
		let lu = null;
		try {
			const cache = await caches.open("sciz-carte");
			if (data.sciz_garde) return await cache.put("/sciz-carte/" + genre, new Response(texte, { headers: {
				"x-cle": cle,
				"x-lu": String(Date.now())
			} }));
			const r = await cache.match("/sciz-carte/" + genre);
			if (r && r.headers.get("x-cle") === cle && Date.now() - r.headers.get("x-lu") < 36e5) lu = await r.text();
		} catch {}
		if (data.sciz_relit) source.postMessage({
			sciz_reserve: id,
			texte: lu
		}, SCIZ);
	}
	// Un écho laissé pendant que le joueur est sur la page : la pastille et les échos affichés suivent, sans recharger
	const VEILLE = 3e4;
	let veilleA = Date.now();
	async function veille() {
		if (document.hidden || coterie === null || Date.now() - veilleA < VEILLE - 1e3) return;
		veilleA = Date.now();
		const [de, id] = [moi, coterie];
		const neuf = await appel("/api/extension/moi").catch(() => null);
		if (!neuf || moi !== de || coterie !== id || JSON.stringify(neuf) === JSON.stringify(moi)) return;
		if (!neuf.coteries.some((c) => c.id === coterie)) return charge();
		const nombre = (m) => m.coteries.find((c) => c.id === coterie).echos || 0;
		const arrive = nombre(neuf) > nombre(moi);
		const proies = JSON.stringify(mesProies());
		moi = neuf;
		memorise("moi." + troll, moi);
		panneau();
		if (arrive) relisEchos();
		if (JSON.stringify(mesProies()) !== proies) rafraichit();
	}
	const ecoute = (i) => {
		i.addEventListener("load", () => {
			i.dataset.pret = "1";
		});
		return i;
	};
	const ditA = (i, m) => {
		if (i.dataset.pret) i.contentWindow.postMessage(m, SCIZ);
		else i.addEventListener("load", () => i.contentWindow.postMessage(m, SCIZ), { once: true });
	};
	const estAffiche = (e) => e.checkVisibility ? e.checkVisibility() : e.getClientRects().length > 0;
	// Une page fermée ou réduite ne se relit pas : ses échos passeraient en « lu » sans avoir été vus
	function relisEchos() {
		var _cadres$get;
		for (const i of [(_cadres$get = cadres.get("echos")) === null || _cadres$get === void 0 ? void 0 : _cadres$get.querySelector("iframe"), cadreAccueil]) if ((i === null || i === void 0 ? void 0 : i.dataset.pret) && estAffiche(i)) ditA(i, { sciz_maj: true });
	}
	setInterval(veille, VEILLE);
	setInterval(() => {
		if (!document.hidden) relisEchos();
	}, 1e4);
	document.addEventListener("visibilitychange", veille);
	window.addEventListener("message", (e) => {
		if (e.origin !== SCIZ || !e.data) return;
		if (typeof e.data.sciz_carte === "string") ecrit("carte.filtres", e.data.sciz_carte);
		if (typeof e.data.sciz_zones === "string") ecrit("carte.zones", e.data.sciz_zones);
		if (e.data.sciz_echos) {
			const c = moi === null || moi === void 0 ? void 0 : moi.coteries.find((x) => x.id === e.data.sciz_echos.coterie);
			if (c) {
				var _e$data$sciz_echos$lu;
				c.echos = Number(e.data.sciz_echos.n) || 0;
				for (const t of c.titres || []) if ((_e$data$sciz_echos$lu = e.data.sciz_echos.lus) === null || _e$data$sciz_echos$lu === void 0 ? void 0 : _e$data$sciz_echos$lu.includes(t.id)) t.neuf = false;
				memorise("moi." + troll, moi);
				panneau();
			}
		}
		if (e.data.sciz_hauteur && cadreAccueil && e.source === cadreAccueil.contentWindow) {
			const { total, h } = e.data.sciz_hauteur;
			cadreAccueil.style.height = Math.min(Number(h) || 0, 2e4) + "px";
			cadreAccueil.parentElement.classList.toggle("attend", !total);
		}
		if (e.data.sciz_brouillon) {
			const { coterie: c, texte } = e.data.sciz_brouillon;
			try {
				if (texte) sessionStorage.setItem("sciz.brouillon." + troll + "." + Number(c), String(texte));
				else sessionStorage.removeItem("sciz.brouillon." + troll + "." + Number(c));
			} catch {}
		}
		if (e.data.sciz_reduit) {
			const f = fenetres.liste.find((x) => {
				var _cadres$get2;
				return ((_cadres$get2 = cadres.get(x.cle)) === null || _cadres$get2 === void 0 ? void 0 : _cadres$get2.querySelector("iframe").contentWindow) === e.source;
			});
			if (f) reduit(f);
		}
		if (e.data.sciz_relit || e.data.sciz_garde) reserveCarte(e);
		if (e.data.sciz_proies && e.data.sciz_proies.coterie === coterie && Array.isArray(e.data.sciz_proies.paires)) gardeProies(e.data.sciz_proies.paires);
		if (typeof e.data.sciz_jeton !== "string") return;
		garde(e.data.sciz_jeton);
		charge();
	});
	// ---------- Ajouts dans les cases
	// Couleurs et textures du thème « MountyHall » du site (src/plugins/vuetify.js, src/styles/mh.css)
	const PARCHEMIN = "#e9e2cf url('data:image/webp;base64,UklGRmIDAABXRUJQVlA4IFYDAADwFgCdASqAAIAAPlEokkcjoqGjIIgAcAoJaWeYJTkhjtyuJsPCuBa/8ujs/4sK0FuDndrfjsA1u/t/wFpXnVgNMMXu0Rrc1vJO0yOujZ6ElA1zrpC13MZZQ665Xi7ZDQCUfH/hnuoC8buhvvOZKf7kSceiULp1Wmob7EgBoSY3Fu2D83q0dsVZXD3CWPshAfOxoEUSRUgQ6JWxY413j+BHT6Fzpbe8niW9bKYgAEqd77u+HGMvRADRd/5U+Dn5zwAA/vneEj76M6ak3v6qp6/WkI6SoPvwJMnLx9Cm29cDvS0kvIwCc4G6/XPPt7AaFLgd7j0ks9KTFoievkzpn/Fl06Z7cva2I4geGwFycOK+fC5AiycD2bhJt2aaI6QPu8P4+z53Yuc66wWeHXJxIb/GiuDA9642PSWFwoEUt+UfQUu+zK2bwKDEzyfIYzWbhiZ+fPoWA9JfOHIwXXnOapuUPjvzePi82OnazdoXkMW+ecNDF0TKdNM/gMRY+ioYh8TYorxvgttaAcKOVInPUK33McP50QCT+WjO0X4zKuILde14xFbPh3pGL0ZfQ4oPKgFD3sA/0nv8WpM4zSXjq4QksV1TsktTTWHOyK2TYMs7wg24MZ8Z5nRRxi1RRQa7FnJslkbRn8kcCz8cPjgQeO7XIrqkPfDFoFJJ2Yayjsu6P0lQK4s/kiHQnggXKFkxkmYePiYaVMXgXQchOmlVIMIc6AMq2Nl+A6Tdh4LUhuw4EdpTmrYyLKzp6RKz+qKzzVyJ2FKOYU6vREkf3T+rY6zPh1fRNInqVmWe6P433TreNdvvlWnRhnGcxktFCYad2zfn1QYje/CR3z3kqYHlwaE85tFYIunoYTdTpfZb0TgMVBPeXOD2vo9raGrVuDGMg64IgRhk+GbsOgDCQiQR+eq59nAMScdFdYodVFSgmM2fDcyWEypKyHl/0e943xfZJ/AJSdrHHYnC2y8RUh7Lp9Jg/LyEORCjwsUsyfgQ6JOiD/d4i00KpMQKzprgtju4IZA/thFrBWXa494gxFT/QETSvwRFQ/fjZlO+T0sONOKBwCiDBA8uVFIxIy1kM42bg8iKtqEJuHDiNL1FiMJmC0S5w2i1Jxp1YzEvRAUTdGhy5CmhFFAAAA==')";
	const ENTETE = "#d1cbb3 url('data:image/webp;base64,UklGRpoDAABXRUJQVlA4II4DAACwFACdASqAAIAAPlEokEcjoqGhIIggcAoJaWT+wjjNllwSJcRjuBa+8u3yR6IBKgj/J2Aa3cAhzDZs9NGnliisgyKeW4imjbpX9JVYxiJhv17UZ3ne70eyNXPb8n+hZ46TkfqIc9+QVC6+oR4CASl+3xFbXedD8idijW0uR37zwb4kRgkWciWjwJpXLOUbAdUPrvCeMapLwetKl2qOQ92d1sBW2Qf14t1w49IgjgAA/vcBuLPrwRa6AZEjf/Du5uvWriNDb2qfohJbvBiZ/Y5IquDfPeo/wjWaQ1ORdrxZ8s40wd8LMsDHXIPpcCo4P7YQlGR77WCEDeXIvUF0qNWrRbmkKBjKoyeGjVEtYtEyG1MA+JIzzOb7E7OvcnowDWH00ltcim3Ruuj28o+EQfCR8hCd6rykiFWNmGugL4TbOnQEc06V2obDm+HIAk8I5mzqdWFf+UieMTM2Ei+3X0mokhyPOXnaeKyWmLSXvk7IihbeZccgcVDxTsBKPm8TIjcPr3POi7PvaWopWqFDXKEvOtT9yMb3/yOw+WZEvxpNLi8lLiRp4S2U+8Gzz12y1w+BK+i/zeqClCv0B9ykIdMb7tz9Z/ppLPogtPQ/qbpfNVmun2Frs7hg1jzaUqffCREWTLqVkAlJ28noPebPjU5UMUsbdcAXSJj3R5RyM9G7xGMOxM7mRUsEHADq07MSgGyFAPmhoR0CHSblWmyfeTGetRnA6DfbL5wBosOcTZw327xdyH/6KfqCKYbp9DJ2AE+kx7vdV6YWNugA6NogyNd2HGtmdteyKgbKl6zsOFuWT/SpCb+z//WvF9oTNhm/GQrqhPpyGtCfa0sltS2chxc/DkHq4f7IJQLYBG9HaeMF8UBTzQ0Jf3vNCJcCpu+xYZrNGTtfoWR5hiS06foLDk2CUUaz0cA7LtWCN1LacnIS4rWSr8LwHwqjQseGr4d9yXoz7MNKY/xmhCi7GaQIsgHmgPikvbJzpjNIoYUh0UDu7qxRucPdaVB+k1w0NmhNUdFDstBl3ZFdSgURH00V/fO5LUY7WZohL0n3hZ9CplmKSOOWZ+l9z33n+5uhhivGNOafEk7iZ4WSC7XBqNKs8Zy4bh2QtRm7OjEp5WPM2cx/2LVWDDjtFctiW0nNIZMfcJRSJIPAqVqWu4wO+IbRKNBRw05XA0yk0+qK1ACkPF/pU9+2H6/REpYH/FNogAAA')";
	const POLICE = "'Trebuchet MS', Trebuchet, 'Fira Sans', 'Segoe UI', sans-serif";
	const STYLE_CASE = `
    :host { all: initial; display: block; color: inherit; font: inherit; }
    .l { display: flex; gap: 2px 8px; align-items: flex-start; font-size: 0.95em; font-weight: normal; }
    :host([data-sciz="evenement"]) { margin: 4px 0 3px; padding: 3px 8px; font-family: ${POLICE}; text-align: left; color: #221a15; background: ${PARCHEMIN}; border: 1px solid #a3967a; border-left: 5px solid #8a0000; border-radius: 2px 5px 5px 2px; box-shadow: 0 1px 2px rgba(51, 38, 28, 0.35); }
    .l + .l { margin-top: 3px; padding-top: 3px; border-top: 1px dotted #33261c; }
    .texte { flex: 1; min-width: 0; } .texte b { color: #8a0000; }
    :host([data-place="suite"]) { display: inline-block; vertical-align: middle; margin: 0 0 0 6px; }
    .proie { box-sizing: border-box; display: inline-flex; align-items: center; gap: 3px; max-width: min(230px, 30vw); vertical-align: middle; padding: 1px 7px; border: 1px solid #8a0000; border-radius: 9px; background: #8a0000; color: #fff; font: bold 11px/14px ${POLICE}; white-space: nowrap; }
    button.proie { background: var(--sciz-cible, #8a0000); border-color: var(--sciz-cible, #8a0000); padding: 0 5px 0 1px; height: 18px; gap: 2px; }
    .proie span { overflow: hidden; text-overflow: ellipsis; } .proie svg { flex: none; }; color: #8a0000; }
    :host([data-place="suite"]) .l { gap: 4px; align-items: center; }
    :host([data-etiquette]) { margin-left: 6px; padding: 1px 6px; font-family: ${POLICE}; color: #221a15; background: ${PARCHEMIN}; border: 1px solid #a3967a; border-left: 4px solid #8a0000; border-radius: 2px 4px 4px 2px; }
    :host([data-sciz="troll"][data-etiquette]) { margin-left: 3px; padding: 1px 3px 1px 4px; } :host([data-sciz="troll"][data-etiquette]) .l { font-size: 0.85em; gap: 3px; letter-spacing: -0.1px; }
    summary .l { display: inline-flex; align-items: center; vertical-align: middle; font-size: 1em; }
    img { width: 18px; height: 18px; flex: none; } img.logo { width: 21px; height: auto; } a { line-height: 0; } button { all: unset; line-height: 0; cursor: pointer; }
    button:focus-visible, a:focus-visible, summary:focus-visible { outline: 2px solid #33261c; }
    .mail { flex: none; color: #8a0000; padding: 1px 2px; border-radius: 3px; } .mail:hover { background: rgba(138,0,0,.14); }
    summary { cursor: pointer; } pre { font: inherit; white-space: pre-wrap; margin: 2px 0 0; }
    .danger { color: #a3140c; font-weight: bold; } .info { cursor: help; border-bottom: 1px dotted currentColor; }
    .blesse { padding: 0 4px; border: 0; border-radius: 3px; color: #fff; }`;
	const STYLE_BLOC = `
    details { font-family: ${POLICE}; margin: 4px 0; background: ${PARCHEMIN}; color: #221a15; border: 1px solid #33261c; font-size: 0.95em; }
    details summary { padding: 3px 6px; font-weight: bold; background: ${ENTETE}; } summary img { vertical-align: middle; margin-right: 4px; }
    table { border-collapse: collapse; width: 100%; } th { text-align: left; font-weight: bold; } .droite { text-align: right; } .milieu { text-align: center; }
    @media (min-width: 701px) { th.nom { width: 100%; } th, td { white-space: nowrap; } td.nom, .groupe th { white-space: normal; } }
    th, td { padding: 2px 6px; border-top: 1px dotted #33261c; } a { color: #8a0000; font-weight: bold; }
    .marque { margin-left: 6px; padding: 0 5px; border: 1px solid #8a0000; border-radius: 3px; font-size: 0.8em; white-space: nowrap; background: #8a0000; color: #fff; }
    .marque.hors { background: none; border: 1px dashed #6b5a4a; color: #4a3b2e; }`;
	// Une case ne porte qu'un ajout par genre ; le refaire à l'identique ne touche pas la page.
	// Les événements vont sous le texte du jeu, le reste à la suite sur la même ligne.
	function pose(parent, genre, cle, contenu) {
		let hote = [...parent.children].find((c) => c.dataset.sciz === genre);
		if (hote && hote.dataset.cle === cle) return;
		if (!hote) {
			hote = el("span");
			hote.dataset.sciz = genre;
			if (genre !== "evenement") hote.dataset.place = "suite";
			hote.attachShadow({ mode: "open" });
			// Juste après le nom, la proie en dernier : avant les icônes de Mountyzilla, qu'il les ait déjà mises ou non
			const enfants = [...parent.children];
			const nom = genre === "evenement" ? -1 : enfants.findIndex((c) => c.tagName === "A");
			parent.insertBefore(hote, nom < 0 ? null : enfants.slice(nom + 1).find((c) => !c.dataset.sciz || genre !== "proie" && c.dataset.sciz === "proie") || null);
		}
		hote.dataset.cle = cle;
		const ajout = contenu();
		// Une chauve-souris seule n'a pas besoin d'étiquette
		hote.toggleAttribute("data-etiquette", !["evenement", "proie"].includes(genre) && ajout.some((x) => x.textContent.trim()));
		metDans(hote.shadowRoot, el("style", { textContent: STYLE_CASE }), ...ajout);
	}
	const retire = (parent, genre) => {
		var _find;
		return (_find = [...parent.children].find((c) => c.dataset.sciz === genre)) === null || _find === void 0 ? void 0 : _find.remove();
	};
	const nettoie = () => {
		document.querySelectorAll("[data-sciz]").forEach((e) => e.remove());
		document.querySelectorAll("[data-sciz-seul]").forEach((e) => e.removeAttribute("data-sciz-seul"));
	};
	const icone = (nom) => /^[\w.-]+$/.test(nom || "") ? el("img", {
		src: SCIZ + "/static/" + nom,
		alt: ""
	}) : null;
	// « SCIZ » et l'icône de lien : le site, dans un onglet
	// Icônes des cartes : la chauve-souris de SCIZ en contour, copier, copié
	const dessin = (d) => "<svg width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linejoin=\"round\" stroke-linecap=\"round\" aria-hidden=\"true\"><path d=\"" + d + "\"/></svg>";
	const CONTOUR = dessin("M9.6 6.4L10.6 6.9L11.5 8.4L12.7 8.3L13.6 6.6L14.6 6.5L15.0 8.4L14.4 9.8L14.6 10.8L15.9 10.1L17.0 7.8L18.3 7.9L20.5 9.3L22.7 12.1L23.0 13.0L22.8 13.7L20.6 13.8L19.0 15.4L16.2 15.6L14.8 16.8L14.1 17.6L12.6 16.7L11.6 16.7L9.8 17.6L7.8 15.6L5.2 15.5L3.4 13.8L1.4 13.8L1.0 13.4L1.6 11.6L2.9 9.8L6.3 7.7L7.0 7.8L8.1 10.0L9.4 10.8L9.6 9.9L9.0 8.7L9.0 7.5z").replace("width=\"18\" height=\"18\" viewBox=\"0 0 24 24\"", "width=\"24\" height=\"16\" viewBox=\"0 4 24 16\"").replace("1.8", "1.4");
	// Mêmes icônes que le menu du site
	const dessinPlein = (d, t) => "<svg width=\"" + t + "\" height=\"" + t + "\" viewBox=\"0 0 24 24\" fill=\"currentColor\" aria-hidden=\"true\" style=\"display: block;\"><path d=\"" + d + "\"/></svg>";
	const ICONE_CRAYON = "M14.06,9L15,9.94L5.92,19H5V18.08L14.06,9M17.66,3C17.41,3 17.15,3.1 16.96,3.29L15.13,5.12L18.88,8.87L20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18.17,3.09 17.92,3 17.66,3M14.06,6.19L3,17.25V21H6.75L17.81,9.94L14.06,6.19Z";
	const ICONE_HAUT = "M13,20H11V8L5.5,13.5L4.08,12.08L12,4.16L19.92,12.08L18.5,13.5L13,8V20Z";
	const ICONE_BAS = "M11,4H13V16L18.5,10.5L19.92,11.92L12,19.84L4.08,11.92L5.5,10.5L11,16V4Z";
	const ICONE_CORBEILLE = "M6,19A2,2 0 0,0 8,21H16A2,2 0 0,0 18,19V7H6V19M8,9H16V19H8V9M15.5,4L14.5,3H9.5L8.5,4H5V6H19V4H15.5Z";
	const ICONE_POIGNEE = "M7,19V17H9V19H7M11,19V17H13V19H11M15,19V17H17V19H15M7,15V13H9V15H7M11,15V13H13V15H11M15,15V13H17V15H15M7,11V9H9V11H7M11,11V9H13V11H11M15,11V9H17V11H15M7,7V5H9V7H7M11,7V5H13V7H11M15,7V5H17V7H15Z";
	const ICONE_PROIES = "M11,2V4.07C7.38,4.53 4.53,7.38 4.07,11H2V13H4.07C4.53,16.62 7.38,19.47 11,19.93V22H13V19.93C16.62,19.47 19.47,16.62 19.93,13H22V11H19.93C19.47,7.38 16.62,4.53 13,4.07V2M11,6.08V8H13V6.09C15.5,6.5 17.5,8.5 17.92,11H16V13H17.91C17.5,15.5 15.5,17.5 13,17.92V16H11V17.91C8.5,17.5 6.5,15.5 6.08,13H8V11H6.09C6.5,8.5 8.5,6.5 11,6.08M12,11A1,1 0 0,0 11,12A1,1 0 0,0 12,13A1,1 0 0,0 13,12A1,1 0 0,0 12,11Z";
	const ICONE_ECHOS = "M12,8H4A2,2 0 0,0 2,10V14A2,2 0 0,0 4,16H5V20A1,1 0 0,0 6,21H8A1,1 0 0,0 9,20V16H12L17,20V4L12,8M15,15.6L13,14H4V10H13L15,8.4V15.6M21.5,12C21.5,13.71 20.54,15.26 19,16V8C20.53,8.75 21.5,10.3 21.5,12Z";
	const COPIER = dessin("M9 9h11v11H9zM5 15H4V4h11v1");
	const COPIE = dessin("M5 13l4 4L19 7");
	const lienSciz = (chemin) => el("a", {
		href: SCIZ + chemin,
		target: "_blank",
		rel: "noopener",
		title: "Ouvrir dans SCIZ",
		ariaLabel: "Ouvrir dans SCIZ",
		innerHTML: CONTOUR
	});
	function boutonCopier(texte) {
		const b = el("button", {
			type: "button",
			title: "Copier",
			ariaLabel: "Copier dans le presse-papiers",
			innerHTML: COPIER
		});
		b.addEventListener("click", async () => {
			try {
				await navigator.clipboard.writeText(texte);
				Object.assign(b, {
					innerHTML: COPIE,
					title: "Copié",
					ariaLabel: "Copié"
				});
			} catch {
				b.title = b.ariaLabel = "Copie refusée par le navigateur";
			}
			setTimeout(() => Object.assign(b, {
				innerHTML: COPIER,
				title: "Copier",
				ariaLabel: "Copier dans le presse-papiers"
			}), 1500);
		});
		return b;
	}
	const boutonFermer = (onclick) => el("button", {
		type: "button",
		className: "ferme",
		textContent: "×",
		title: "Fermer",
		ariaLabel: "Fermer",
		onclick
	});
	const boutonReduire = (onclick) => el("button", {
		type: "button",
		className: "reduit",
		title: "Réduire",
		ariaLabel: "Réduire",
		innerHTML: dessin("M5 18h14"),
		onclick
	});
	const boutonPlein = (f, e) => {
		const b = el("button", {
			type: "button",
			onclick: () => {
				f.plein = !f.plein;
				e.classList.toggle("plein", f.plein);
				if (!f.plein) dansEcran(e, e.offsetLeft, e.offsetTop);
				montre();
				gardeFenetres();
			}
		});
		const montre = () => {
			b.innerHTML = dessin(f.plein ? "M4 14h6v6M20 10h-6V4" : "M5 5h14v14H5z");
			b.title = b.ariaLabel = f.plein ? "Taille normale" : "Plein écran";
		};
		montre();
		return b;
	};
	const logo = () => el("img", {
		src: SCIZ + "/static/sciz-logo-quarter.png",
		alt: "",
		className: "logo"
	});
	const ligne = (...x) => el("span", { className: "l" }, ...x.filter(Boolean).map((t) => typeof t === "string" ? el("span", { textContent: t }) : t));
	// « Qui sur qui : résultat (jets) » : le résultat ressort, le début redit la ligne du jeu
	function resultat(texte) {
		const [, debut, fait, fin] = /^(.*?\) : )([^(]+)(.*)$/.exec(texte) || [
			null,
			texte,
			"",
			""
		];
		return el("span", {}, debut, el("b", { textContent: fait }), fin);
	}
	// Un résumé, et le reste au clic
	const detail = (resume, ...texte) => el("details", {}, el("summary", {}, ...[resume].flat()), el("pre", {}, ...texte));
	// Une seule bulle à la fois. Au survol (ou au clavier) elle suit la souris ; un clic la fixe : elle se déplace et se ferme.
	let attenteBulle = 0;
	let attendue = null;
	let tourBulle = 0;
	let montree = null;
	let fixee = null;
	// Une fiche gardée ouverte devient un onglet quand une autre prend sa place ; oublie : le joueur la ferme
	function fermeBulle(oublie) {
		clearTimeout(attenteBulle);
		tourBulle++;
		bulle.hidden = true;
		bulle.classList.remove("fixee", "plein");
		const f = fixee;
		montree = fixee = null;
		if (!f) return;
		f.reduite = true;
		if (oublie) fenetres.liste = fenetres.liste.filter((x) => x !== f);
		afficheFenetres();
	}
	function range(onglet) {
		const retour = montree;
		fermeBulle(!onglet);
		retour === null || retour === void 0 ? void 0 : retour.focus();
	}
	// fiche : { entete, corps : la demande, present, espece : [nom, âge] à comparer dans le bestiaire, page : son adresse sur sciz.fr }
	// e : sa chauve-souris, absente au retour d'un onglet ; f : sa fenêtre, si elle est gardée ouverte
	async function montreFiche({ entete, corps, present, espece, page }, e, f) {
		var _d$fiche, _d$fiche2, _await$bestiaire;
		let posee = !!e && montree === e;
		if (fixee && fixee !== f) fermeBulle();
		clearTimeout(attenteBulle);
		const ce = ++tourBulle;
		let titre = entete;
		montree = e;
		fixee = f;
		bulle.classList.toggle("fixee", !!f);
		bulle.classList.toggle("plein", !!(f === null || f === void 0 ? void 0 : f.plein));
		bulle.setAttribute("role", f ? "dialog" : "tooltip");
		const remplit = (...x) => {
			bulle.ariaLabel = titre;
			metDans(bulle, el("div", { className: "entete" }, el("span", { textContent: titre }), el("span", { className: "outils" }, texteCarte ? boutonCopier(texteCarte) : null, page ? lienSciz(page) : null, boutonReduire(() => range(true)), f ? boutonPlein(f, bulle) : null, boutonFermer(() => range(false)))), ...x, el("div", { className: "clic" }, el("b", { textContent: "Clic" }), f ? " : fermer" : " : garder ouvert" + (corps.proie && adminIci() ? " et modifier" : "")));
			bulle.hidden = false;
			const b = bulle.getBoundingClientRect();
			if (posee) dansEcran(bulle, b.left, b.top);
			else if (e) {
				const r = e.getBoundingClientRect();
				dansEcran(bulle, r.right + 8 + b.width > innerWidth ? r.left - b.width - 8 : r.right + 8, r.top);
			} else dansEcran(bulle, f.x, f.y);
			if (f) retientPlace(f, bulle);
		};
		texteCarte = "";
		remplit(el("p", { textContent: "Chargement…" }));
		const bestiaire = espece && demande("fiche", {
			nom: espece[0],
			age: espece[1]
		});
		const d = corps.proie ? { fiche: ficheProie(corps.proie, await demande("vue", { proies: mesProies() }), present) } : await demande(corps.mail ? "mail" : "fiche", corps);
		if (ce !== tourBulle) return;
		if (f && (d === null || d === void 0 ? void 0 : d.fiche)) {
			f.titre = d.fiche.title;
			gardeFenetres();
		}
		const vide = () => [el("p", { textContent: d ? corps.mail ? "Ce mail n'est plus disponible." : "Votre coterie n'a pas de fiche à montrer ici." : "SCIZ ne répond pas." })];
		if (bestiaire && !compare((d === null || d === void 0 || (_d$fiche = d.fiche) === null || _d$fiche === void 0 ? void 0 : _d$fiche.fields) || [], []).length) titre = "Ce que dit le bestiaire de cette espèce";
		if ((d === null || d === void 0 ? void 0 : d.fiche) || !bestiaire) remplit(...(d === null || d === void 0 ? void 0 : d.fiche) ? contenuFiche(d.fiche, present) : vide(), ...(d === null || d === void 0 || (_d$fiche2 = d.fiche) === null || _d$fiche2 === void 0 ? void 0 : _d$fiche2.proie) ? echosProie(d.fiche.proie, !!f) : [], bestiaire ? el("small", { textContent: "Bestiaire : chargement…" }) : "");
		posee = true;
		if (!bestiaire) return;
		// Le bestiaire peut prendre une à deux secondes : il vient compléter ce qui est déjà lisible
		const b = (_await$bestiaire = await bestiaire) === null || _await$bestiaire === void 0 ? void 0 : _await$bestiaire.fiche;
		if (ce !== tourBulle) return;
		remplit(...(d === null || d === void 0 ? void 0 : d.fiche) || b ? contenuFiche((d === null || d === void 0 ? void 0 : d.fiche) || { title: espece[0] + " [" + espece[1] + "]" }, present, b) : vide());
	}
	// Une chauve-souris et sa bulle
	function chauveSouris(entete, corps, { present, espece, page } = {}) {
		return avecBulle(el("button", {
			type: "button",
			ariaLabel: entete
		}, logo()), "fiche " + (corps.etre || espece.join(" ")), {
			entete,
			corps,
			present,
			espece,
			page
		});
	}
	// La bulle au survol, gardée ouverte au clic
	function avecBulle(e, cle, fiche) {
		const { entete, espece } = fiche;
		const bientot = () => {
			if ((fixee === null || fixee === void 0 ? void 0 : fixee.cle) === cle) return;
			clearTimeout(attenteBulle);
			attendue = e;
			attenteBulle = setTimeout(() => montreFiche(fiche, e, null), 250);
		};
		// Seulement ce qui est à elle : perdre le focus ne doit pas fermer la bulle d'une autre
		const quitte = () => {
			if (attendue === e) clearTimeout(attenteBulle);
			if (montree === e && !fixee) fermeBulle();
		};
		e.addEventListener("pointerenter", (v) => {
			if (v.pointerType !== "touch") bientot();
		});
		e.addEventListener("pointerleave", quitte);
		e.addEventListener("focus", () => {
			try {
				if (e.matches(":focus-visible")) bientot();
			} catch {}
		});
		e.addEventListener("blur", quitte);
		e.addEventListener("click", (v) => {
			gardeOuverte(cle, espece ? espece[0] : entete, fiche, e, !v.detail);
		});
		return e;
	}
	async function gardeOuverte(cle, titre, fiche, e, clavier) {
		if ((fixee === null || fixee === void 0 ? void 0 : fixee.cle) !== cle) {
			let f = fenetres.liste.find((x) => x.cle === cle);
			if (!f) fenetres.liste.push(f = {
				cle,
				titre,
				fiche,
				reduite: true
			});
			seule(f);
			Object.assign(f, {
				fiche,
				reduite: false
			});
			const prete = montreFiche(fiche, e, f);
			afficheFenetres();
			await prete;
		}
		if (clavier && (fixee === null || fixee === void 0 ? void 0 : fixee.cle) === cle) bulle.querySelector(".ferme").focus();
	}
	// Le mail de MountyHall derrière un événement ; rien n'est chargé avant le clic
	function boutonMail(mail, etre) {
		const nom = "Mail de MountyHall";
		const b = el("button", {
			type: "button",
			className: "mail",
			title: nom,
			ariaLabel: nom,
			innerHTML: dessin("M3 5h18v14H3zM3 6l9 7 9-7")
		});
		b.addEventListener("click", (v) => {
			v.stopPropagation();
			gardeOuverte("mail " + mail, nom, {
				entete: nom,
				corps: {
					mail,
					etre
				}
			}, b, !v.detail);
		});
		return b;
	}
	// Le texte est écrit pour Discord : seuls le gras et les « \\ » d'échappement servent ici
	const brut = (t) => t.replace(/\*\*(.+?)\*\*/g, "$1").replace(/\\([^\w\s])/g, "$1");
	let texteCarte = "";
	const texteDiscord = (t) => t.split(/\*\*(.+?)\*\*/).map((x, i) => {
		const p = x.replace(/\\([^\w\s])/g, "$1");
		return i % 2 ? el("b", { textContent: p }) : p;
	});
	// « Vu le… par… » passe en petit sous la fiche ; sans intérêt pour ce que le joueur a sous les yeux (present)
	const contenuFiche = (f, present, espece) => {
		var _f$footer;
		if (f.mail) {
			texteCarte = f.mail;
			return [
				el("b", {
					className: "titre",
					textContent: f.title
				}),
				el("pre", { textContent: f.mail }),
				el("small", { textContent: f.footer.text })
			];
		}
		const petit = (((_f$footer = f.footer) === null || _f$footer === void 0 ? void 0 : _f$footer.text) || "").split("\n");
		if (espece === null || espece === void 0 ? void 0 : espece.footer) petit.push("Bestiaire : " + espece.footer.text);
		let champs = (f.fields || []).map((c) => {
			if (c.name !== "Position") return c;
			const [ou, ...vu] = c.value.split("\n");
			petit.unshift(...vu.map((v) => v.replace(/^vu/, "Vu")));
			return {
				...c,
				value: ou
			};
		});
		let tableau = null;
		if (espece) {
			const cdm = compare(champs, []).length;
			const capa = (c) => /^Capacité/.test(c.name);
			if (cdm) {
				const lus = compare(champs, espece.fields);
				const noms = new Set([...lus.map((l) => l[0]), "Divers"]);
				champs = [...champs.filter((c) => !noms.has(c.name)), ...champs.some(capa) ? [] : espece.fields.filter(capa)];
				tableau = el("table", { className: "compare" }, el("thead", {}, el("tr", {}, ...[
					"",
					"CdM",
					"Bestiaire"
				].map((t) => el("th", {
					scope: "col",
					textContent: t
				})))), el("tbody", {}, ...lus.map(([nom, a, b]) => el("tr", {}, el("th", {
					scope: "row",
					textContent: nom
				}), el("td", {}, el("b", { textContent: a || "?" })), el("td", { textContent: b || "?" })))));
			} else champs = [...champs, ...espece.fields];
		}
		const estCapa = (c) => /^(Compétences|Sortilèges)/.test(c.name);
		const capas = champs.filter(estCapa);
		champs = champs.filter((c) => !estCapa(c));
		const notes = petit.filter((l) => l && !(present && /^(Vu|Position vue) le /.test(l))).join("\n");
		texteCarte = [
			f.title,
			f.description,
			...[...champs, ...capas].map((c) => c.name + (c.value.includes("\n") ? " :\n" : " : ") + brut(c.value)),
			...[...(tableau === null || tableau === void 0 ? void 0 : tableau.rows) || []].map((r) => [...r.cells].map((x) => x.textContent).join(" | ").replace(/^ \| /, "Carac. | ")),
			notes
		].filter(Boolean).join("\n");
		// Trois par ligne ; un champ large termine la ligne commencée plutôt que d'y laisser un champ seul
		let rang = 0;
		const place = (c) => {
			const libre = 3 - rang % 3;
			rang = c.inline ? rang + 1 : 0;
			return c.inline ? "" : libre < 3 ? "span " + libre : "1 / -1";
		};
		const long = champs.some((c) => c.name !== "Recap" && c.value.split("\n").length > 6);
		const grille = (liste) => liste.length ? el("div", { className: "champs" }, ...liste.map((c) => el("div", { style: "grid-column: " + (long ? c.inline ? "" : "1 / -1" : place(c)) }, el("b", { textContent: c.name }), el("div", { className: c.name !== "Recap" && c.value.split("\n").length > 6 ? "long" : "" }, .../^(Bonus\/Malus|PV à venir)$/.test(c.name) ? [brut(c.value)] : texteDiscord(c.value))))) : null;
		return [
			el("b", {
				className: "titre",
				textContent: f.title
			}),
			f.description ? el("div", { textContent: f.description }) : null,
			grille(champs),
			tableau,
			capas.length ? el("details", {
				className: "capas",
				ontoggle: () => {
					const r = bulle.getBoundingClientRect();
					dansEcran(bulle, r.left, r.top);
				}
			}, el("summary", { textContent: "Compétences et sortilèges" }), ...capas.map((c) => el("div", {}, / \(suite\)$/.test(c.name) ? null : el("b", { textContent: c.name }), el("div", { textContent: c.value })))) : null,
			notes ? el("small", { textContent: notes }) : null
		].filter(Boolean);
	};
	// ---------- Ma Vue
	const table = (bloc) => document.querySelector("#VUE_" + bloc + " tbody");
	const lignes = (bloc) => {
		var _table;
		return [...((_table = table(bloc)) === null || _table === void 0 ? void 0 : _table.rows) || []].filter((tr) => tr.querySelector("td.ref") && caseNom(tr));
	};
	const ref = (tr) => Number(tr.querySelector("td.ref").textContent);
	const refs = (bloc) => lignes(bloc).map(ref).sort((a, b) => a - b);
	// La case Dist. a aussi une valeur de tri quand le joueur affiche les distances en H|V
	// (celle de Guilde aussi) ; celle du nom n'en a pas toujours : sa colonne la désigne alors
	const caseNom = (tr) => {
		var _tr$closest$tHead;
		return [...tr.cells].find((td) => "sortValue" in td.dataset && !td.matches(".dist, .col-auto-mask")) || tr.cells[[...((_tr$closest$tHead = tr.closest("table").tHead) === null || _tr$closest$tHead === void 0 || (_tr$closest$tHead = _tr$closest$tHead.rows[0]) === null || _tr$closest$tHead === void 0 ? void 0 : _tr$closest$tHead.cells) || []].findIndex((c) => c.textContent.trim() === "Nom")];
	};
	const nomDe = (tr) => caseNom(tr).dataset.sortValue || caseNom(tr).textContent.trim();
	function position() {
		try {
			return JSON.parse(document.getElementById("position").dataset.position);
		} catch {
			return null;
		}
	}
	// Ajout unique dans la page, juste avant un élément du jeu
	function avant(cible, genre, cle, style, contenu) {
		const ancien = document.querySelector("[data-sciz=\"" + genre + "\"]");
		if ((ancien === null || ancien === void 0 ? void 0 : ancien.dataset.cle) === cle) return;
		ancien === null || ancien === void 0 ? void 0 : ancien.remove();
		const hote = el("div");
		hote.dataset.sciz = genre;
		hote.dataset.cle = cle;
		hote.attachShadow({ mode: "open" }).append(el("style", { textContent: style }), ...contenu());
		cible.before(hote);
	}
	// Jamais de ligne ajoutée aux tableaux du jeu, ni de colonne (sauf les cases d'un écho, le temps du choix) : Mountyzilla y associe les lignes aux données par
	// leur rang et n'ajoute ses colonnes qu'aux siennes. Ce que la vue ne montre pas va dans un bloc à part, au-dessus.
	// Nos tableaux prennent l'habit de ceux du jeu, quel que soit son thème : police, fonds, traits, liens
	function habit(nom) {
		var _h$rows$;
		const tr = [
			nom,
			"monstres",
			"trolls",
			"tresors",
			"champignons",
			"lieux"
		].flatMap(lignes)[0];
		if (!tr) return "";
		const c = getComputedStyle(tr.cells[0]);
		const a = tr.querySelector("a:not([data-sciz])");
		const l = a && getComputedStyle(a);
		const fond = (...x) => {
			const g = x.filter(Boolean).map((e) => getComputedStyle(e)).find((g) => g.backgroundImage !== "none" || !/^(transparent|rgba\(.*, 0\))$/.test(g.backgroundColor));
			return g ? "background: " + g.backgroundColor + " " + g.backgroundImage + ";" : "";
		};
		const h = tr.closest("table").tHead;
		return `table { font-family: ${c.fontFamily}; font-size: ${c.fontSize}; line-height: ${c.lineHeight}; color: ${c.color}; } th, td { padding: ${c.paddingTop} 4px; border: ${c.borderTopWidth} ${c.borderTopStyle} ${c.borderTopColor}; }
      tbody tr { ${fond(tr.cells[0], tr, tr.parentElement)} } thead tr { ${fond(h === null || h === void 0 || (_h$rows$ = h.rows[0]) === null || _h$rows$ === void 0 ? void 0 : _h$rows$.cells[0], h === null || h === void 0 ? void 0 : h.rows[0], h)} } thead th { font-weight: normal; } ${l ? `td > a { color: ${l.color}; font-weight: ${l.fontWeight}; text-decoration: ${l.textDecorationLine}; }` : ""}`;
	}
	// Mêmes colonnes, même ordre et même alignement que le jeu : Dist., Réf., Nom, ce que SCIZ ajoute, et toujours X, Y, N à droite
	const COTES = {
		"Dist.": "droite",
		"Réf.": "droite",
		"Niv.": "milieu",
		X: "milieu x",
		Y: "milieu y",
		N: "milieu",
		MM: "milieu",
		Nom: "nom"
	};
	const tetes = (noms) => el("thead", {}, el("tr", {}, ...noms.map((t) => el("th", {
		textContent: t,
		scope: "col",
		className: t === "Nom" ? "nom" : COTES[t] ? "droite" : ""
	}))));
	const cases = (noms, valeurs) => valeurs.map((c, i) => el("td", { className: COTES[noms[i]] || "" }, ...[c !== null && c !== void 0 ? c : ""].flat().map((x) => typeof x === "object" ? x : String(x))));
	// « Vue de X », « Combat de X » : par X ; « Sa propre vue », « Lui-même (vue) » : par lui-même
	const parQui = (s) => !s || s === "Inconnue" ? "" : " par " + (/^(Sa |Son |Lui-même)/.test(s) ? "lui-même" : s.replace(/^.*? de (?!piège)/, ""));
	const vuLe = (t, source) => (t.vu_le || "") + (source ? parQui(t.source) : "");
	// Le nom et, à sa suite, l'étiquette puis la proie : les mêmes que sur une ligne du jeu
	function nomComplet(lien, genre, contenu, p, ...reste) {
		const boite = el("span", {}, lien, ...reste);
		pose(boite, genre, "", () => contenu);
		if (p) pose(boite, "proie", "", () => [etiquetteProie(p)]);
		return [...boite.childNodes];
	}
	function bloc(nom, genre, titre, ouvert, entetes, rangs) {
		var _document$getElementB, _lit$genre;
		const parent = (_document$getElementB = document.getElementById("VUE_" + nom)) === null || _document$getElementB === void 0 ? void 0 : _document$getElementB.parentElement;
		if (!parent) return;
		let hote = parent.querySelector(":scope > [data-sciz=\"" + genre + "\"]");
		const cle = JSON.stringify(rangs.map((r) => [r.cle, r.proie && cleProie(r.proie)]));
		const proies = rangs.filter((r) => r.proie).length;
		if (hote && hote.dataset.cle === cle) return;
		ouvert = (_lit$genre = lit("blocs", {})[genre]) !== null && _lit$genre !== void 0 ? _lit$genre : ouvert;
		hote === null || hote === void 0 ? void 0 : hote.remove();
		if (!rangs.length) return;
		hote = el("div");
		hote.dataset.sciz = genre;
		hote.dataset.cle = cle;
		// Sur téléphone, le tableau est plus large que l'écran : la bordure va jusqu'à son bout
		hote.attachShadow({ mode: "open" }).append(el("style", { textContent: STYLE_CASE + STYLE_BLOC + "details { min-width: min-content; } " + barreProie(".ligne-proie td:first-child") + habit(nom) }), el("details", {
			open: ouvert,
			ontoggle: (e) => {
				if (e.target.open !== ouvert) {
					ouvert = e.target.open;
					ecrit("blocs", {
						...lit("blocs", {}),
						[genre]: ouvert
					});
				}
			}
		}, el("summary", {}, logo(), titre, ...proies ? [" ", el("span", {
			className: "proie",
			innerHTML: dessinPlein(ICONE_PROIES, 11)
		}, el("span", { textContent: proies > 1 ? proies + " proies" : "1 proie" }))] : []), el("table", {}, tetes(entetes), el("tbody", {}, ...rangs.map((r) => el("tr", {
			title: r.titre || "",
			className: r.proie ? "ligne-proie" : "",
			style: r.proie ? styleTeinte(premierDe(r.proie)) : ""
		}, ...cases(entetes, r.cases)))))));
		parent.prepend(hote);
	}
	// SCIZ envoie l'heure de Paris étiquetée GMT : on la relit telle quelle
	const quand = (d) => {
		const t = new Date(d);
		return isNaN(t) ? "" : t.toLocaleString("fr-FR", {
			timeZone: "UTC",
			day: "2-digit",
			month: "2-digit",
			hour: "2-digit",
			minute: "2-digit"
		});
	};
	// Heure de Paris, écrite comme si elle était UTC, à l'image des heures du jeu
	const maintenant = () => Date.parse(new Date().toLocaleString("sv-SE", { timeZone: "Europe/Paris" }).replace(" ", "T") + "Z");
	let membres = new Set();
	const lienTroll = (t, present) => chauveSouris(membres.has(t.id) ? "Trõll de votre coterie" : "Trõll hors coterie, d'après ce que votre coterie en a vu", { etre: t.id }, {
		present,
		page: "/trollarium?" + new URLSearchParams({
			c: coterie,
			t: t.id
		})
	});
	// Choisir les destinataires d'un écho : une colonne de cases avant le nom, comme Mountyzilla
	const nomsCoches = new Map();
	const coche = (t) => {
		nomsCoches.set(t.id, t.nom);
		const la = dejaDedans(t.id);
		return el("input", {
			type: "checkbox",
			checked: la ? !sortantes.has(t.id) : coches.has(t.id),
			title: la ? "Dans cet écho de chasse : décocher pour la retirer" : "",
			ariaLabel: "Choisir " + t.nom,
			style: "display: block; width: 12px; height: 12px; margin: 0 auto; cursor: pointer;",
			onchange: (e) => cocheTroll(t.id, e.target.checked)
		});
	};
	const dejaDedans = (id) => choix === "proies" && !!echoChasse && mesProies().some(([m, , cle]) => m === id && cle === echoChasse.cle);
	const choisissable = (id) => choix === "proies" ? !membres.has(id) && id !== troll : membres.has(id);
	function cocheTroll(id, oui) {
		if (!choisissable(id)) return;
		if (dejaDedans(id)) sortantes[oui ? "delete" : "add"](id);
		else coches[oui ? "add" : "delete"](id);
		montreChoix();
	}
	// shortcut: Mountyzilla chargé après notre colonne garde ses rangs de titres décalés d'une case, à revoir s'il se charge un jour plus tard que nous
	function colonneChoix(nom) {
		const t = document.getElementById("VUE_" + nom);
		const rangs = lignes(nom);
		if (!rangs.length) return;
		const ajoute = (avant, ...contenu) => {
			var _avant$previousElemen;
			if (!avant || ((_avant$previousElemen = avant.previousElementSibling) === null || _avant$previousElemen === void 0 ? void 0 : _avant$previousElemen.dataset.sciz) === "coche") return;
			const c = el(avant.tagName.toLowerCase(), { style: "display: table-cell; width: 18px; padding: 0 2px; vertical-align: middle; cursor: pointer;" }, ...contenu);
			c.dataset.sciz = "coche";
			avant.before(c);
		};
		const titres = [...t.tHead.rows[0].cells];
		ajoute(titres.find((c) => c.textContent.trim() === "Nom"));
		for (const tr of rangs) ajoute(caseNom(tr), ...choisissable(ref(tr)) ? [coche({
			id: ref(tr),
			nom: nomDe(tr)
		})] : []);
		// Le temps du choix : pas de seconde colonne de cases (celle de Mountyzilla, qui ne se referme pas), et sur un écran étroit
		// la place vient des Actions, sinon des noms passeraient à la ligne
		const caches = [[...rangs[0].cells].findIndex((c) => !c.dataset.sciz && c.querySelector("input[type=\"checkbox\"]")), innerWidth < 900 ? [...t.tHead.rows[0].cells].findIndex((c) => c.textContent.trim() === "Actions") : -1].filter((i) => i >= 0);
		const regle = caches.map((i) => "#" + t.id + " > * > tr > :nth-child(" + (i + 1) + ")").join(", ");
		const style = document.getElementById("sciz-" + t.id) || document.head.appendChild(el("style", { id: "sciz-" + t.id }));
		style.dataset.sciz = "coche";
		if (style.textContent !== (regle && regle + " { display: none !important; }")) style.textContent = regle && regle + " { display: none !important; }";
		montreChoix();
	}
	function finChoix() {
		document.querySelectorAll("[data-sciz=\"coche\"]").forEach((c) => c.remove());
	}
	if (estVue) {
		// Toute la case est cliquable, et le clic ne déplie pas la ligne sur téléphone
		document.addEventListener("click", (e) => {
			var _e$target$closest, _e$target, _e$target$closest2, _e$target2;
			// Mountyzilla ouvre ses propres cases : ce sont les siennes ou les nôtres
			if (choix && ((_e$target$closest = (_e$target = e.target).closest) === null || _e$target$closest === void 0 || (_e$target$closest = _e$target$closest.call(_e$target, "#trolls input[type=\"button\"]")) === null || _e$target$closest === void 0 ? void 0 : _e$target$closest.value.startsWith("Envoyer..."))) choisit(false);
			const td = choix && ((_e$target$closest2 = (_e$target2 = e.target).closest) === null || _e$target$closest2 === void 0 ? void 0 : _e$target$closest2.call(_e$target2, "#VUE_trolls tbody td[data-sciz=\"coche\"], #VUE_monstres tbody td[data-sciz=\"coche\"]"));
			const c = td && td.querySelector("input[type=\"checkbox\"]");
			if (!c) return;
			e.stopPropagation();
			if (e.target !== c) {
				c.checked = !c.checked;
				cocheTroll(ref(td.parentElement), c.checked);
			}
		}, true);
	}
	const cleTroll = (t) => [
		choix && choisissable(t.id) && [
			choix,
			echoChasse === null || echoChasse === void 0 ? void 0 : echoChasse.cle,
			dejaDedans(t.id)
		],
		t.id,
		t.pdv,
		t.pdv_max,
		t.pa,
		t.dla,
		t.dla_suivante,
		t.pv_a_venir,
		t.pv_bas
	].join("|");
	const infosTroll = (t, present) => {
		var _t$pv_bas;
		const [pv, reste] = etatTroll(t, maintenant());
		const vie = pv && el("b", { textContent: pv });
		const bas = (_t$pv_bas = t.pv_bas) !== null && _t$pv_bas !== void 0 ? _t$pv_bas : null;
		if (vie && bas !== null) {
			if (bas < t.pdv) vie.append(" → " + bas);
			vie.style.background = bas ? couleurPv({
				pdv: bas,
				pdv_max: t.pdv_max
			}) : "#000";
		} else if (vie) vie.style.color = couleurPv(t);
		if (vie && t.pv_a_venir) Object.assign(vie, {
			title: t.pv_a_venir,
			className: "info"
		});
		if (vie && bas !== null) vie.classList.add("blesse");
		return [ligne(el("span", {}, vie, pv && reste ? " | " : "", reste), lienTroll(t, present))];
	};
	// Le jeu donne la même largeur aux colonnes Nom, Guilde et Race : le nom et ce que SCIZ y ajoute prennent ce que les autres n'utilisent pas
	function ajusteTrolls() {
		const t = document.getElementById("VUE_trolls");
		const col = (nom) => {
			var _t$tHead;
			return [...(t === null || t === void 0 || (_t$tHead = t.tHead) === null || _t$tHead === void 0 || (_t$tHead = _t$tHead.rows[0]) === null || _t$tHead === void 0 ? void 0 : _t$tHead.cells) || []].find((c) => c.textContent.trim() === nom && c.offsetWidth);
		};
		const [nom, ...autres] = [
			"Nom",
			"Guilde",
			"Race"
		].map(col);
		for (const c of autres) if (c) c.style.width = c.style.boxSizing = "";
		if (masque || !nom || autres.includes(undefined)) return;
		const large = (c) => c.getBoundingClientRect().width;
		const place = [nom, ...autres].reduce((n, c) => n + large(c), 0);
		const { tableLayout, width } = t.style;
		Object.assign(t.style, {
			tableLayout: "auto",
			width: "max-content"
		});
		const besoin = [nom, ...autres].map((c) => Math.ceil(large(c)) + 2);
		Object.assign(t.style, {
			tableLayout,
			width
		});
		const l = largeurs(place, ...besoin);
		Object.assign(autres[0].style, {
			boxSizing: "border-box",
			width: l.guilde + "px"
		});
		Object.assign(autres[1].style, {
			boxSizing: "border-box",
			width: l.race + "px"
		});
	}
	// « Blessé 37-49 % | 143-163/260-280 PV », comme /sciz recap : [élément ou null, clé]
	function blessure(b) {
		if (!b) return [null, ""];
		const [min, max] = b.blessure || [];
		const titre = !b.blessure ? "Blessé" : max === 0 ? "Indemne" : "Blessé " + (min === max ? min : min + "-" + max) + " %";
		const fort = el("b", { textContent: titre });
		if (b.blessure) fort.style.color = couleurPv({
			pdv: 100 - (min + max) / 2,
			pdv_max: 100
		});
		return [el("span", {}, fort, " | " + b.pv + " PV"), titre + b.pv];
	}
	// Dernières positions connues dans la zone que le jeu affiche (limite choisie par le joueur), absentes du tableau
	// Sur téléphone, « Tous les trõlls », « Tous les monstres »... montrent toute la vue, mais la page y donne encore la portée réduite
	const toute = /^\?(monstres|trolls|tresors|champignons|lieux|cenotaphes)\b/.test(location.search);
	const zone = (ici) => {
		var _ref2, _ref3;
		return ici ? { zone: {
			x: ici.x,
			y: ici.y,
			n: ici.n,
			h: (_ref2 = toute ? null : ici.porteeH) !== null && _ref2 !== void 0 ? _ref2 : ici.vueH,
			v: (_ref3 = toute ? null : ici.porteeV) !== null && _ref3 !== void 0 ? _ref3 : ici.vueV
		} } : {};
	};
	const parDistance = (ici, liste) => liste.map((t) => ({
		...t,
		dist: distance(ici, {
			x: t.pos_x,
			y: t.pos_y,
			n: t.pos_n
		})
	})).sort((a, b) => a.dist - b.dist);
	const cleRang = (t) => [
		t.id,
		t.dist,
		t.vu_le
	];
	// Le trõll connecté d'abord : le jeu l'omet parfois de sa propre vue, ou le range après d'autres
	function moiEnTete(trolls, ici) {
		var _document$querySelect;
		const tableau = document.getElementById("VUE_trolls");
		const premiere = lignes("trolls")[0];
		if (premiere && ref(premiere) === troll) return (_document$querySelect = document.querySelector("[data-sciz=\"moi\"]")) === null || _document$querySelect === void 0 ? void 0 : _document$querySelect.remove();
		const t = {
			...trolls.find((x) => x.id === troll) || {
				id: troll,
				nom: (moi === null || moi === void 0 ? void 0 : moi.nom) || "Vous"
			},
			...ici && {
				pos_x: ici.x,
				pos_y: ici.y,
				pos_n: ici.n
			}
		};
		const pos = [
			t.pos_x,
			t.pos_y,
			t.pos_n
		];
		avant(tableau, "moi", [
			cleTroll(t),
			t.niv,
			...pos
		].join("|"), STYLE_CASE + STYLE_BLOC + "table { margin: 4px 0; background: " + PARCHEMIN + "; color: #221a15; border: 1px solid #33261c; font-size: .95em; font-family: " + POLICE + "; }", () => [el("table", { ariaLabel: "Votre trõll" }, el("tbody", {}, el("tr", {}, ...[
			choix === "trolls" && membres.has(t.id) && coche(t),
			el("span", {
				className: "marque",
				style: "margin: 0",
				textContent: "Vous"
			}),
			t.id,
			el("a", {
				href: "javascript:PVT(" + troll + ")",
				textContent: t.nom
			}),
			t.guilde_nom,
			t.niv && "Niv. " + t.niv,
			t.race,
			pos.every((v) => v != null) && pos.join(" | ")
		].filter(Boolean).map((c) => el("td", {}, c)), el("td", {}, ...infosTroll(t)))))]);
	}
	// ---------- Échos de chasse : les proies désignées par un admin, signalées sur leur ligne de la vue
	// [[monstre, trõll, écho de chasse, sa version]] : les miennes, et celles de toute la coterie pour un admin
	function mesProies() {
		var _moi$coteries$find;
		return (moi === null || moi === void 0 || (_moi$coteries$find = moi.coteries.find((c) => c.id === coterie)) === null || _moi$coteries$find === void 0 ? void 0 : _moi$coteries$find.proies) || [];
	}
	const adminIci = () => {
		var _moi$coteries$find2;
		return !!(moi === null || moi === void 0 || (_moi$coteries$find2 = moi.coteries.find((c) => c.id === coterie)) === null || _moi$coteries$find2 === void 0 ? void 0 : _moi$coteries$find2.admin);
	};
	// Ce que mesProies dit maintenant, complété par la réponse du serveur, qui peut dater d'avant un retrait : Map(id → proie)
	function proiesVues(d) {
		const su = new Map(((d === null || d === void 0 ? void 0 : d.proies) || []).map((p) => [p.id, p]));
		const out = new Map();
		const rangs = {};
		for (const [id, t, cle] of mesProies()) {
			var _su$get, _su$get2;
			const deCetEcho = rangs[cle] || (rangs[cle] = new Map());
			if (!deCetEcho.has(id)) deCetEcho.set(id, deCetEcho.size + 1);
			const p = out.get(id) || out.set(id, {
				nom: "N° " + id,
				...su.get(id),
				id,
				mienne: false,
				pour: [],
				echos: new Map()
			}).get(id);
			const e = p.echos.get(cle) || p.echos.set(cle, {
				...(_su$get = su.get(id)) === null || _su$get === void 0 || (_su$get = _su$get.echos) === null || _su$get === void 0 ? void 0 : _su$get[cle],
				cle,
				rang: deCetEcho.get(id),
				pour: [],
				ids: new Map(),
				mienne: false
			}).get(cle);
			const nom = t === troll ? "vous" : ((_su$get2 = su.get(id)) === null || _su$get2 === void 0 || (_su$get2 = _su$get2.noms) === null || _su$get2 === void 0 ? void 0 : _su$get2[t]) || String(t);
			const deja = [...p.echos.values()].some((x) => x !== e && x.ids.has(t));
			e.ids.set(t, nom);
			for (const x of deja ? [e] : [p, e]) {
				x.mienne || (x.mienne = t === troll);
				x.pour[t === troll ? "unshift" : "push"](nom);
			}
		}
		// Donnée par plusieurs échos de chasse : les miens d'abord
		for (const p of out.values()) p.echos = [...p.echos.values()].sort((a, b) => b.mienne - a.mienne);
		return out;
	}
	const pourQui = (p, liste = p.pour) => p.tous === liste.length ? ["toute la coterie"] : liste;
	// Pour qui est cet écho : [[texte, bulle]]. Les groupes choisis et leurs membres, puis les trõlls d'aucun de ces groupes
	function visesPar(p, e) {
		const g = (e.groupes || []).map(([nom, trolls]) => [nom, trolls.filter((t) => e.ids.has(t))]).filter(([, trolls]) => trolls.length);
		if (!g.length) return pourQui(p, e.pour).map((nom) => [nom, ""]);
		const compris = new Set(g.flatMap(([, trolls]) => trolls));
		return [...g.map(([nom, trolls]) => [nom, nom + " : " + trolls.map((t) => e.ids.get(t)).join(", ")]), ...[...e.ids].filter(([t]) => !compris.has(t)).map(([, nom]) => [nom, ""])];
	}
	// Les lignes des proies : le fond des en-têtes du bloc « Échos de chasse », en couleur pleine car le tableau du jeu est vert
	// Tous de la même profondeur que le rouge de SCIZ, le premier ; les mêmes que dans modules/proies.py
	const TEINTES = [
		"#8a0000",
		"#004395",
		"#005725",
		"#7c6702",
		"#573319",
		"#484848",
		"#582493",
		"#005860",
		"#800953",
		"#9a4901"
	];
	const teinteDe = (e) => TEINTES.includes(e.couleur) ? e.couleur : TEINTES[0];
	const styleTeinte = (e) => "--sciz-cible: " + teinteDe(e);
	// Au hasard, parmi celles qu'aucun écho de la coterie n'a ; toutes prises : une autre que la sienne
	function autreTeinte(e, proies) {
		const prises = new Set([...proies.values()].flatMap((p) => p.echos.map(teinteDe)));
		const libres = TEINTES.filter((c) => !prises.has(c));
		const parmi = libres.length ? libres : TEINTES.filter((c) => c !== teinteDe(e));
		return parmi[Math.floor(Math.random() * parmi.length)];
	}
	// Une barre de la couleur de l'écho, tout à gauche de la ligne
	const barreProie = (td) => td + " { box-shadow: inset 5px 0 0 var(--sciz-cible, #8a0000) !important; }";
	const STYLE_LIGNE_PROIE = barreProie(":is(#VUE_monstres, #VUE_trolls) tr:has(> td > [data-sciz=\"proie\"]) > td:first-child") + " :is(#VUE_monstres, #VUE_trolls) td > [data-sciz] ~ img { margin-left: 6px; vertical-align: middle; }" + " .collapsible-content-inner.horizontal-scroll { height: auto !important; max-height: none !important; overflow-y: hidden !important; }";
	// La cible seule à l'écran, pour la place ; sa fiche dit le reste et permet aux admins de modifier
	const texteProie = (p) => "Proie : " + pourQui(p).join(", ");
	const cleProie = (p) => JSON.stringify([
		p.id,
		p.nom,
		texteProie(p),
		p.echos.map((e) => [
			e.cle,
			e.rang,
			e.couleur
		])
	]);
	// Dans plusieurs échos : sa meilleure priorité, parmi les miens d'abord
	const premierDe = (p) => p.echos.filter((e) => e.mienne === p.mienne).reduce((a, b) => b.rang < a.rang ? b : a);
	const rangDe = (p) => premierDe(p).rang;
	const etiquetteProie = (p, present) => avecBulle(el("button", {
		type: "button",
		className: "proie",
		style: styleTeinte(premierDe(p)),
		ariaLabel: "Priorité " + rangDe(p) + ". " + texteProie(p),
		innerHTML: dessinPlein(ICONE_PROIES, 14)
	}, el("b", {}, String(rangDe(p)))), "proie " + p.id, {
		entete: "Écho de chasse",
		corps: { proie: p.id },
		present
	});
	// Pour les admins : les proies de la coterie, groupées par écho de chasse, le plus récent d'abord
	function tableEchos(ici, proies) {
		const rangs = new Map(["monstres", "trolls"].flatMap(lignes).map((tr) => [ref(tr), tr]));
		const groupes = new Map();
		for (const p of proies.values()) for (const e of p.echos) groupes.set(e.cle, [...groupes.get(e.cle) || [], [p, e]]);
		const ligneProie = ([p, e]) => {
			const tr = rangs.get(p.id);
			const pos = tr ? [
				"x",
				"y",
				"n"
			].map((c) => {
				var _tr$querySelector;
				return parseInt((_tr$querySelector = tr.querySelector("td." + c)) === null || _tr$querySelector === void 0 ? void 0 : _tr$querySelector.textContent);
			}) : [
				p.pos_x,
				p.pos_y,
				p.pos_n
			];
			const connue = pos.every(Number.isFinite);
			const poignee = el("button", {
				type: "button",
				className: "rang",
				title: "Glissez pour changer la priorité (ou flèches haut et bas)",
				ariaLabel: "Priorité " + e.rang + " : " + p.nom + ". Flèches haut et bas pour la changer",
				innerHTML: dessinPlein(ICONE_POIGNEE, 12)
			}, el("b", {}, String(e.rang)));
			return {
				id: p.id,
				rang: e.rang,
				cases: [
					connue && ici ? distance(ici, {
						x: pos[0],
						y: pos[1],
						n: pos[2]
					}) : "?",
					poignee,
					p.id,
					nomComplet(el("a", {
						href: "javascript:" + (p.id > 3e5 ? "PVM(" : "PVT(") + Number(p.id) + ")",
						draggable: false,
						textContent: p.nom
					}), "monstre", [ligne(blessure(p.etat)[0], chauveSouris("Ce que votre coterie sait de cette proie", { etre: p.id }, { present: !!tr }))], null, el("button", {
						type: "button",
						className: "retire",
						title: "Retirer cette proie",
						innerHTML: dessinPlein(ICONE_CORBEILLE, 18),
						ariaLabel: "Retirer " + p.nom + " de l'écho de chasse " + nomEcho(e),
						onclick: async (v) => {
							const b = v.currentTarget;
							b.disabled = true;
							await retireProie({
								retire: p.id,
								echo: e.cle
							});
							b.disabled = false;
						}
					})),
					tr ? "dans votre vue" : p.vu_le || "",
					...connue ? pos : [
						"",
						"",
						""
					]
				]
			};
		};
		const entete = (p, e) => {
			const vises = visesPar(p, e);
			return el("div", { title: "Pour : " + e.pour.join(", ") }, el("button", {
				type: "button",
				className: "retire",
				title: "Modifier cet écho de chasse",
				ariaLabel: "Modifier l'écho de chasse " + nomEcho(e) + ", pour " + vises.map(([t]) => t).join(", "),
				innerHTML: dessinPlein(ICONE_CRAYON, 18),
				onclick: () => choisitProies(true, e.cle)
			}), el("button", {
				type: "button",
				className: "proie",
				title: "Changer de couleur",
				ariaLabel: "Changer la couleur de l'écho de chasse " + nomEcho(e),
				innerHTML: dessinPlein(ICONE_PROIES, 14),
				onclick: async (v) => {
					const b = v.currentTarget;
					b.disabled = true;
					await retireProie({
						couleur: autreTeinte(e, proies),
						echo: e.cle
					});
					b.disabled = false;
				}
			}), "Pour ", ...vises.flatMap(([texte, bulle], i) => [i ? ", " : "", el("span", bulle ? {
				title: bulle,
				className: "nom-groupe"
			} : {}, texte)]), el("small", { textContent: [e.par && "demandé par " + e.par, e.le && "le " + e.le].filter(Boolean).join(" ") }));
		};
		const noms = [
			"Dist.",
			"Prio.",
			"Réf.",
			"Nom",
			"Vu le",
			"X",
			"Y",
			"N"
		];
		return el("table", {}, tetes(noms), ...[...groupes].sort(([a], [b]) => a < b ? 1 : -1).map(([cle, siennes]) => {
			const [p, e] = siennes[0];
			const enCours = choix === "proies" && (echoChasse === null || echoChasse === void 0 ? void 0 : echoChasse.cle) === cle;
			return glissable(cle, el("tbody", { style: styleTeinte(e) }, el("tr", { className: "groupe" + (enCours ? " modifie" : "") }, el("th", {
				colSpan: noms.length,
				scope: "rowgroup"
			}, entete(p, e))), ...siennes.map(ligneProie).sort((a, b) => a.rang - b.rang).map((l) => {
				const tr = el("tr", {}, ...cases(noms, l.cases));
				tr.dataset.proie = l.id;
				return tr;
			})));
		}));
	}
	// Ranger les proies d'un écho : glisser leur ligne (par la poignée au doigt), ou les flèches sur la poignée
	function glissable(cle, corps) {
		const rangees = () => [...corps.querySelectorAll("tr[data-proie]")];
		const ordre = () => rangees().map((tr) => Number(tr.dataset.proie));
		const range = (avant) => {
			const o = ordre();
			if (o.join() !== avant) retireProie({
				ordre: o,
				echo: cle
			});
		};
		corps.addEventListener("pointerdown", (v) => {
			const tr = v.target.closest("tr[data-proie]");
			if (!tr || v.button || rangees().length < 2 || !(v.target.closest(".rang") || v.pointerType === "mouse" && !v.target.closest("a, button"))) return;
			v.preventDefault();
			const depart = ordre().join();
			const bouge = (m) => {
				const sur = rangees().find((x) => {
					const r = x.getBoundingClientRect();
					return x !== tr && m.clientY > r.top && m.clientY < r.bottom;
				});
				if (!sur) return;
				const r = sur.getBoundingClientRect();
				tr.classList.add("glisse");
				if (m.clientY < r.top + r.height / 2) sur.before(tr);
				else sur.after(tr);
			};
			const fin = (m) => {
				for (const [q, f] of [
					["pointermove", bouge],
					["pointerup", fin],
					["pointercancel", fin]
				]) removeEventListener(q, f);
				tr.classList.remove("glisse");
				if (corps.isConnected && m.type === "pointerup") range(depart);
				else rafraichit();
			};
			for (const [q, f] of [
				["pointermove", bouge],
				["pointerup", fin],
				["pointercancel", fin]
			]) addEventListener(q, f);
		});
		corps.addEventListener("keydown", (v) => {
			var _v$target$closest;
			const tr = (_v$target$closest = v.target.closest(".rang")) === null || _v$target$closest === void 0 ? void 0 : _v$target$closest.closest("tr");
			const voisin = tr && {
				ArrowUp: tr.previousElementSibling,
				ArrowDown: tr.nextElementSibling
			}[v.key];
			if (!(voisin === null || voisin === void 0 ? void 0 : voisin.dataset.proie)) return;
			v.preventDefault();
			const depart = ordre().join();
			if (v.key === "ArrowUp") voisin.before(tr);
			else voisin.after(tr);
			tr.querySelector(".rang").focus();
			range(depart);
		});
		return corps;
	}
	const nomEcho = (e) => e.le ? "du " + e.le : "";
	function ficheProie(id, d, present) {
		var _blessure$;
		const p = proiesVues(d).get(id);
		if (!p) return null;
		const champ = (name, value, inline) => value ? {
			name,
			value,
			inline
		} : null;
		return {
			title: p.nom + (p.nom.includes(id) ? "" : " (" + id + ")"),
			fields: [champ("État", (_blessure$ = blessure(p.etat)[0]) === null || _blessure$ === void 0 ? void 0 : _blessure$.textContent, true), champ("Dernière position", !present && Number.isFinite(p.pos_x) ? [
				p.pos_x,
				p.pos_y,
				p.pos_n
			].join(" / ") + (p.vu_le ? ", le " + p.vu_le : "") : "", true)].filter(Boolean),
			proie: p
		};
	}
	// Ses échos de chasse ; gardee : la fiche est fixée, ses boutons sont donc à portée
	function echosProie(p, gardee) {
		return p.echos.map((e) => {
			const texte = [
				"Priorité " + e.rang,
				"Pour " + visesPar(p, e).map(([t, bulle]) => bulle ? bulle.replace(" : ", " (") + ")" : t).join(", "),
				e.par && "Demandé par " + e.par + (e.le ? ", le " + e.le : "")
			].filter(Boolean).join("\n");
			texteCarte += "\nÉcho de chasse :\n" + texte;
			const ordre = [...new Set(mesProies().filter((x) => x[2] === e.cle).map(([m]) => m))];
			const k = ordre.indexOf(p.id);
			const b = (title, icone, quoi, possible = true) => el("button", {
				type: "button",
				title,
				innerHTML: dessinPlein(icone, 18),
				ariaLabel: title + " : écho de chasse " + nomEcho(e),
				disabled: !possible,
				onclick: async (v) => {
					const c = v.currentTarget;
					c.disabled = true;
					await retireProie({
						...quoi(),
						echo: e.cle
					});
					c.disabled = false;
				}
			});
			const vers = (n) => () => {
				const o = ordre.filter((m) => m !== p.id);
				o.splice(n, 0, p.id);
				return { ordre: o };
			};
			return el("div", { className: "echo-proie" }, el("p", { textContent: texte }), gardee && adminIci() ? el("div", {}, b("Monter dans les priorités", ICONE_HAUT, vers(k - 1), k > 0), b("Descendre dans les priorités", ICONE_BAS, vers(k + 1), k >= 0 && k < ordre.length - 1), b("Retirer cette proie", ICONE_CORBEILLE, () => ({ retire: p.id }))) : "");
		});
	}
	function marqueProies(nom, proies) {
		if (!document.getElementById("sciz-proies")) document.head.appendChild(el("style", {
			id: "sciz-proies",
			textContent: STYLE_LIGNE_PROIE
		})).dataset.sciz = "style";
		for (const tr of lignes(nom)) {
			const p = proies.get(ref(tr));
			if (!p) {
				retire(caseNom(tr), "proie");
				continue;
			}
			tr.style.setProperty("--sciz-cible", teinteDe(premierDe(p)));
			pose(caseNom(tr), "proie", cleProie(p), () => [etiquetteProie(p, true)]);
		}
	}
	// Celles que ni le jeu ni la zone ne montrent, avec leur dernière position connue
	const proiesAilleurs = (proies, connus, troll) => [...proies.values()].filter((p) => p.id > 3e5 !== troll && !connus.has(p.id));
	// Les proies d'abord, puis par distance ; « ? » sans position
	function rangeBloc(ici, liste, proies) {
		const situe = (t) => Number.isFinite(t.pos_x);
		return [...parDistance(ici, liste.filter(situe)), ...liste.filter((t) => !situe(t)).map((t) => ({
			...t,
			dist: "?",
			pos_x: "",
			pos_y: "",
			pos_n: "",
			vu_le: ""
		}))].sort((a, b) => proies.has(b.id) - proies.has(a.id));
	}
	function gardeProies(paires) {
		const ici = moi === null || moi === void 0 ? void 0 : moi.coteries.find((c) => c.id === coterie);
		if (!ici || !paires) return;
		ici.proies = paires;
		if (choix === "proies") finChoix();
		memorise("moi." + troll, moi);
		rafraichit();
		// Sa fiche est ouverte : elle suit, ou se ferme si ce n'est plus une proie
		const id = fixee === null || fixee === void 0 ? void 0 : fixee.fiche.corps.proie;
		if (!id) return;
		if (paires.some((x) => x[0] === id)) montreFiche(fixee.fiche, montree, fixee);
		else fermeBulle(true);
	}
	// Montré tout de suite, puis confirmé par le serveur ; refusé : on revient en arrière
	const vueDesProies = () => "/api/extension/" + coterie + "/vue" + JSON.stringify({ proies: mesProies() });
	let fileProies = Promise.resolve();
	let dernierEnvoi = 0;
	async function retireProie(quoi) {
		const de = coterie;
		const envoi = ++dernierEnvoi;
		const avant = mesProies();
		const montre = (paires) => {
			const vue = demandes.get(vueDesProies());
			const ici = moi === null || moi === void 0 ? void 0 : moi.coteries.find((c) => c.id === de);
			if (!ici) return;
			ici.proies = paires;
			const cle = vueDesProies();
			if (vue && !demandes.has(cle)) demandes.set(cle, vue.then((d) => !quoi.couleur || !(d === null || d === void 0 ? void 0 : d.proies) ? d : {
				...d,
				proies: d.proies.map((p) => {
					var _p$echos;
					return ((_p$echos = p.echos) === null || _p$echos === void 0 ? void 0 : _p$echos[quoi.echo]) ? {
						...p,
						echos: {
							...p.echos,
							[quoi.echo]: {
								...p.echos[quoi.echo],
								couleur: quoi.couleur
							}
						}
					} : p;
				})
			}));
			if (choix === "proies" && echoChasse && !paires.some((x) => x[2] === echoChasse.cle)) choisitProies(false);
			gardeProies(paires);
		};
		const siennes = avant.filter((x) => x[2] === quoi.echo);
		const autres = avant.filter((x) => x[2] !== quoi.echo);
		montre(quoi.ordre ? [...autres, ...siennes.sort((a, b) => quoi.ordre.indexOf(a[0]) - quoi.ordre.indexOf(b[0]))] : quoi.couleur ? avant.map((x) => x[2] === quoi.echo ? [
			x[0],
			x[1],
			x[2],
			x[3] + quoi.couleur
		] : x) : avant.filter((x) => x[2] !== quoi.echo || x[0] !== quoi.retire));
		const suite = fileProies.then(() => appel("/api/extension/" + de + "/proies", quoi));
		fileProies = suite.catch(() => {});
		try {
			const d = await suite;
			if (coterie === de && envoi === dernierEnvoi) montre(d.proies);
		} catch (e) {
			if (coterie === de && envoi === dernierEnvoi) gardeProies(avant);
			message = e.statut ? e.message : "SCIZ est injoignable.";
			panneau();
			ouvre(true);
		}
	}
	let destinataires = null;
	const pour = new Set();
	let echoChasse = null;
	const sortantes = new Set();
	let envoi = false;
	let erreurProie = "";
	async function choisitProies(oui, cle) {
		fermeBulle();
		erreurProie = "";
		echoChasse = destinataires = null;
		pour.clear();
		sortantes.clear();
		if (choix === "proies") finChoix();
		choisit(oui && "proies");
		if (!oui) return;
		const de = coterie;
		try {
			const d = await appel("/api/extension/" + de + "/proies");
			if (coterie !== de || choix !== "proies") return;
			destinataires = {
				coterie: de,
				...d
			};
			destinataires.liste = listePour(destinataires);
			if (cle) return prendEcho(cle);
		} catch (e) {
			erreurProie = e.statut ? e.message : "SCIZ est injoignable.";
		}
		montreChoix();
	}
	// Modifier un écho existant : ses proies sont cochées d'office
	function prendEcho(cle) {
		echoChasse = destinataires.echos.find((e) => e.cle === cle) || null;
		pour.clear();
		sortantes.clear();
		if (echoChasse) {
			const { membres, groupes } = destinataires;
			const siens = groupes.filter((g) => {
				var _echoChasse$groupes;
				return (_echoChasse$groupes = echoChasse.groupes) === null || _echoChasse$groupes === void 0 ? void 0 : _echoChasse$groupes.includes(g.id);
			});
			const ids = new Set(echoChasse.trolls);
			const seuls = membres.filter((m) => ids.has(m.id) && !siens.some((g) => g.trolls.includes(m.id)));
			for (const v of !siens.length && seuls.length === membres.length ? ["tous"] : [...siens.map((g) => "groupe:" + g.id), ...seuls.map((m) => "troll:" + m.id)]) pour.add(v);
		}
		destinataires.liste = listePour(destinataires);
		for (const id of [...coches]) if (dejaDedans(id)) coches.delete(id);
		finChoix();
		montreChoix();
		rafraichit();
	}
	// Toute la coterie, des groupes, des trõlls : autant de cases que l'on veut
	function listePour({ membres: m, groupes: g }) {
		const lus = [
			["tous", "Toute la coterie"],
			...g.map((x) => ["groupe:" + x.id, "Groupe " + x.nom]),
			...m.map((x) => [
				"troll:" + x.id,
				x.nom,
				" (" + x.id + ")" + (x.id === troll ? " (vous)" : "")
			])
		];
		const plat = (x) => x.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
		const titre = el("summary", {});
		const dit = () => {
			const noms = lus.filter(([v]) => pour.has(v)).map(([, nom]) => nom);
			titre.textContent = noms.length ? "Pour : " + noms.join(", ") : "Pour qui ?";
			titre.title = noms.join(", ");
		};
		const cases = lus.map(([v, nom, numero]) => el("label", {}, el("input", {
			type: "checkbox",
			value: v,
			onchange: (e) => {
				pour[e.target.checked ? "add" : "delete"](v);
				dit();
				grise();
				const b = barre.querySelector(".lance");
				if (b) b.disabled = !pretProies();
			}
		}), nom + (numero || "")));
		// « Toute la coterie » ou le reste ; un membre déjà compris dans un groupe coché est coché et grisé
		const grise = () => {
			const tous = pour.has("tous");
			const compris = new Set(g.filter((x) => pour.has("groupe:" + x.id)).flatMap((x) => x.trolls.map((t) => "troll:" + t)));
			for (const { firstChild: c } of cases) {
				c.disabled = c.value === "tous" ? !tous && pour.size > 0 : tous || compris.has(c.value);
				c.checked = tous || pour.has(c.value) || compris.has(c.value);
				c.parentElement.style.opacity = c.disabled ? .5 : "";
			}
		};
		dit();
		grise();
		return el("details", { className: "pour" }, titre, el("div", { className: "liste" }, el("input", {
			type: "search",
			placeholder: "Nom ou numéro",
			ariaLabel: "Chercher un trõll ou un groupe",
			oninput: (e) => {
				const q = plat(e.target.value.trim());
				for (const c of cases) c.hidden = !plat(c.textContent).includes(q);
			}
		}), ...cases));
	}
	const pretProies = () => (coches.size > 0 || !!echoChasse) && pour.size > 0 && !envoi;
	async function lanceProies() {
		const de = coterie;
		envoi = true;
		erreurProie = "";
		montreChoix();
		try {
			const d = await appel("/api/extension/" + de + "/proies", {
				mobs: [...coches].map((id) => ({
					id,
					nom: nomsCoches.get(id)
				})),
				pour: [...pour],
				echo: echoChasse === null || echoChasse === void 0 ? void 0 : echoChasse.cle,
				sans: [...sortantes]
			});
			envoi = false;
			if (coterie !== de || choix !== "proies") return;
			choisitProies(false);
			return gardeProies(d.proies);
		} catch (e) {
			envoi = false;
			erreurProie = e.statut ? e.message : "SCIZ est injoignable.";
		}
		montreChoix();
	}
	function barreProies() {
		const annule = el("button", {
			type: "button",
			className: "second",
			textContent: "Annuler",
			onclick: () => choisitProies(false)
		});
		const erreur = erreurProie && el("b", {
			role: "alert",
			textContent: erreurProie
		});
		const n = coches.size;
		const connus = (destinataires === null || destinataires === void 0 ? void 0 : destinataires.coterie) === coterie ? destinataires : null;
		const quoi = n + " proie" + (n > 1 ? "s" : "");
		return [
			echoChasse && el("b", { textContent: "Écho de chasse " + nomEcho(echoChasse) }),
			el("span", {
				ariaLive: "polite",
				textContent: echoChasse ? [n && quoi + " à ajouter", sortantes.size && sortantes.size + " à retirer"].filter(Boolean).join(", ") || "Cochez ou décochez des proies" : n ? quoi : "Cochez des monstres ou des trõlls hors coterie"
			}),
			connus === null || connus === void 0 ? void 0 : connus.liste,
			erreur,
			el("button", {
				type: "button",
				className: "lance",
				textContent: envoi ? "Envoi en cours…" : echoChasse ? "Enregistrer" : "Lancer l'écho de chasse",
				disabled: !pretProies(),
				onclick: lanceProies
			}),
			annule
		];
	}
	const STYLE_RETIRE = `.groupe th, .groupe td { background: none; border-top: 1px solid #33261c; text-align: left; } .groupe .proie { padding: 1px; margin: 0 6px 0 4px; } td .retire { margin-left: 4px; } .groupe .proie:hover, .groupe .proie:focus-visible { box-shadow: 0 0 0 2px rgba(34,26,21,.35); } .groupe.modifie { outline: 2px dashed #221a15; outline-offset: -2px; } .groupe small { margin-left: 8px; font-weight: normal; } .nom-groupe { border-bottom: 1px dotted currentColor; } button { cursor: pointer; font: inherit; } .retire { box-sizing: border-box; display: inline-flex; align-items: center; justify-content: center; vertical-align: middle; width: 24px; height: 24px; margin: -2px 0; padding: 0; border: 0; border-radius: 50%; background: none; color: #b00020; } .retire:hover, .retire:focus-visible { background: rgba(176,0,32,.14); } .retire:disabled { opacity: .4; } .rang { display: inline-flex; align-items: center; gap: 2px; margin: 0; padding: 0 2px; border: 0; background: none; color: #221a15; cursor: grab; touch-action: none; } tr.glisse { background: rgba(138,0,0,.14); cursor: grabbing; user-select: none; }`;
	const VUE = {
		// Sous la carte, pour les admins seulement : les autres ont leurs cibles dans les tableaux
		async echos(demande) {
			const cible = document.getElementById("monstres") || document.getElementById("trolls");
			const efface = () => {
				var _document$querySelect2;
				return (_document$querySelect2 = document.querySelector("[data-sciz=\"echos\"]")) === null || _document$querySelect2 === void 0 ? void 0 : _document$querySelect2.remove();
			};
			if (!cible || !adminIci() || !mesProies().length) return efface;
			const d = await demande("vue", { proies: mesProies() });
			const ici = position();
			return () => {
				const proies = proiesVues(d);
				if (!proies.size) return efface();
				const vus = ["monstres", "trolls"].flatMap(refs).filter((id) => proies.has(id));
				const n = new Set(mesProies().map((x) => x[2])).size;
				avant(cible, "echos", JSON.stringify([
					[...proies.values()].map((p) => [
						cleProie(p),
						p.etat,
						p.pos_x,
						p.pos_y,
						p.pos_n,
						p.vu_le,
						p.echos.map((e) => [e.pour, e.groupes])
					]),
					choix === "proies" && (echoChasse === null || echoChasse === void 0 ? void 0 : echoChasse.cle),
					vus,
					ici && [
						ici.x,
						ici.y,
						ici.n
					],
					coterie
				]), STYLE_CASE + STYLE_BLOC + habit("monstres") + STYLE_RETIRE + "details { margin-bottom: 4px; }" + " @media (max-width: 700px) { thead { display: none; } table, tbody { display: block; } tr { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 10px; padding: 5px 7px; border-top: 1px dotted #33261c; } td { display: block; padding: 0 !important; border: 0 !important; } td:empty { display: none; } tr:not(.groupe) td:first-child::before { content: \"à \"; } tr:not(.groupe) td:nth-child(2) { order: -1; } .x:not(:empty)::after, .y:not(:empty)::after { content: \" /\"; } .milieu { margin-right: -6px; } .groupe th { flex: 1; padding: 0; border: 0; background: none !important; } }", () => {
					var _lit$echos;
					return [el("details", {
						open: (_lit$echos = lit("blocs", {}).echos) !== null && _lit$echos !== void 0 ? _lit$echos : true,
						ontoggle: (e) => ecrit("blocs", {
							...lit("blocs", {}),
							echos: e.target.open
						})
					}, el("summary", {}, logo(), "Échos de chasse de la coterie (" + n + ")"), tableEchos(ici, proies))];
				});
			};
		},
		// Au-dessus des tableaux des monstres et des trõlls, pour les admins de la coterie
		async chasse() {
			return () => document.querySelectorAll("#monstres label.lbl-toggle, #trolls label.lbl-toggle").forEach((titre) => {
				var _titre$querySelector, _moi$coteries$find3;
				(_titre$querySelector = titre.querySelector("[data-sciz=\"chasse\"]")) === null || _titre$querySelector === void 0 ? void 0 : _titre$querySelector.remove();
				if (!Array.isArray(moi === null || moi === void 0 || (_moi$coteries$find3 = moi.coteries.find((c) => c.id === coterie && c.admin)) === null || _moi$coteries$find3 === void 0 ? void 0 : _moi$coteries$find3.proies)) return;
				const nom = choix === "proies" ? "Annuler l'écho de chasse" : "Lancer un écho de chasse";
				const b = el("span", {}, el("button", {
					type: "button",
					className: "mh_form_submit",
					title: nom,
					ariaLabel: nom,
					innerHTML: dessinPlein(ICONE_PROIES, 16),
					style: "margin-left: 5px; padding: 1px 6px; vertical-align: middle; cursor: pointer;"
				}));
				b.dataset.sciz = "chasse";
				b.addEventListener("click", (e) => {
					e.preventDefault();
					e.stopPropagation();
					choisitProies(choix !== "proies");
				});
				titre.append(b);
			});
		},
		async trolls(demande) {
			if (!table("trolls")) return;
			const ici = position();
			const [d, dp] = await Promise.all([demande("vue", {
				trolls: refs("trolls"),
				...zone(ici)
			}), mesProies().length ? demande("vue", { proies: mesProies() }) : null]);
			if (!d) return;
			return () => {
				const connus = new Map(d.trolls.map((t) => [t.id, t]));
				membres = new Set(d.membres);
				const autres = new Set(d.connus);
				const presents = new Set();
				for (const tr of lignes("trolls")) {
					presents.add(ref(tr));
					const t = connus.get(ref(tr));
					if (t) pose(caseNom(tr), "troll", cleTroll(t), () => infosTroll(t, true));
					else if (autres.has(ref(tr))) pose(caseNom(tr), "troll", String(ref(tr)), () => [ligne(lienTroll({
						id: ref(tr),
						nom: nomDe(tr)
					}, true))]);
					else retire(caseNom(tr), "troll");
				}
				const proies = proiesVues(dp);
				marqueProies("trolls", proies);
				if (choix) colonneChoix("trolls");
				ajusteTrolls();
				moiEnTete(d.trolls, ici);
				if (!ici) return;
				const pj = (t) => el("a", {
					href: "javascript:PVT(" + Number(t.id) + ")",
					textContent: t.nom
				});
				// Ceux de la coterie où qu'ils soient, les autres dans la zone affichée
				const ailleurs = [...d.trolls, ...d.caches || []].filter((t) => !presents.has(t.id) && t.id !== troll && [
					t.pos_x,
					t.pos_y,
					t.pos_n
				].every((v) => v !== null));
				const absents = rangeBloc(ici, [...ailleurs, ...proiesAilleurs(proies, new Set([...presents, ...ailleurs.map((t) => t.id)]), true)], proies);
				const aCocher = choix && absents.some((t) => choisissable(t.id));
				bloc("trolls", "absents", "Trõlls non visibles dans votre vue (" + absents.length + ")", false, [
					"Dist.",
					"Réf.",
					...aCocher ? [""] : [],
					"Nom",
					"Niv.",
					"Race",
					"Vu le",
					"X",
					"Y",
					"N"
				], absents.map((t) => ({
					cle: [...cleRang(t), cleTroll(t)],
					proie: proies.get(t.id),
					titre: t.last_profile_update_at ? "Profil du " + quand(t.last_profile_update_at) : "",
					cases: [
						t.dist,
						t.id,
						...aCocher ? [choisissable(t.id) ? coche(t) : ""] : [],
						nomComplet(pj(t), "troll", infosTroll(t), proies.get(t.id), membres.has(t.id) ? el("span", {
							className: "marque",
							textContent: "Coterie"
						}) : el("span", {
							className: "marque hors",
							textContent: "Hors coterie"
						})),
						t.niv,
						t.race,
						vuLe(t, !aCocher),
						t.pos_x,
						t.pos_y,
						t.pos_n
					]
				})));
			};
		},
		async monstres(demande) {
			if (!table("monstres") || !lignes("monstres").length && !mesProies().length) return;
			const noms = lignes("monstres").map((tr) => nomAge(nomDe(tr))).filter(Boolean);
			const uniques = [...new Map(noms.map((n) => [n.join(" "), n])).values()].sort((a, b) => a.join() < b.join() ? -1 : 1);
			const ici = position();
			const flous = lignes("monstres").filter((tr) => estDeguise(nomDe(tr))).map(ref).sort((a, b) => a - b);
			const [d, dp] = await Promise.all([demande("vue", {
				monstres: uniques,
				suivants: refs("monstres"),
				...flous.length ? { flous } : {},
				...zone(ici)
			}), mesProies().length ? demande("vue", { proies: mesProies() }) : null]);
			if (!d) return;
			return () => {
				const connus = new Set(d.monstres);
				const maitres = new Map(d.suivants.map((m) => [m.id, m.nom]));
				const lien = (n, id, present) => {
					const espece = connus.has(n === null || n === void 0 ? void 0 : n.join(" ")) ? n : null;
					return chauveSouris("Ce que votre coterie sait de ce monstre", { etre: id }, {
						present,
						espece,
						page: espece && "/bestiaire?" + new URLSearchParams({
							nom: n[0],
							age: n[1]
						})
					});
				};
				const presents = new Set();
				for (const tr of lignes("monstres")) {
					var _d$noms, _d$blesses;
					presents.add(ref(tr));
					const vrai = (_d$noms = d.noms) === null || _d$noms === void 0 ? void 0 : _d$noms[ref(tr)];
					const n = vrai || nomAge(nomDe(tr));
					const fiche = n && connus.has(n.join(" "));
					const maitre = maitres.get(ref(tr));
					const [etat, cleEtat] = blessure((_d$blesses = d.blesses) === null || _d$blesses === void 0 ? void 0 : _d$blesses[ref(tr)]);
					if (!fiche && !maitre && !etat && !vrai) {
						retire(caseNom(tr), "monstre");
						continue;
					}
					pose(caseNom(tr), "monstre", ref(tr) + "|" + (fiche || vrai ? n.join(" ") : "") + "|" + (maitre || "") + "|" + cleEtat, () => [ligne(vrai && el("b", { textContent: vrai[0] + (vrai[1] ? " [" + vrai[1] + "]" : "") + (etat || maitre ? " | " : "") }), etat, maitre ? (etat ? "| " : "") + "appartenant à " + maitre : null, lien(n, ref(tr), true))]);
				}
				const proies = proiesVues(dp);
				marqueProies("monstres", proies);
				const aCocher = choix === "proies";
				if (aCocher) colonneChoix("monstres");
				if (!ici) return;
				const invisibles = (d.caches || []).filter((m) => !presents.has(m.id) && (peutSeCacher(m.nom) || proies.has(m.id)));
				const loin = proiesAilleurs(proies, new Set([...presents, ...invisibles.map((m) => m.id)]), false).map((p) => {
					const [nom, age] = nomAge(p.nom) || [p.nom];
					return {
						...p,
						nom,
						age
					};
				});
				const etats = {
					...Object.fromEntries(loin.map((p) => [p.id, p.etat])),
					...d.blesses
				};
				const caches = rangeBloc(ici, [...invisibles, ...loin], proies);
				bloc("monstres", "caches", (caches.every((m) => peutSeCacher(m.nom)) ? "Monstres invisibles dans votre vue (" : "Monstres invisibles et proies hors de vue (") + caches.length + ")", false, [
					"Dist.",
					"Réf.",
					...aCocher ? [""] : [],
					"Nom",
					"Vu le",
					"X",
					"Y",
					"N"
				], caches.map((m) => ({
					proie: proies.get(m.id),
					cle: [
						...cleRang(m),
						blessure(etats[m.id])[1],
						aCocher && [echoChasse === null || echoChasse === void 0 ? void 0 : echoChasse.cle, dejaDedans(m.id)],
						maitres.get(m.id),
						connus.has([m.nom, m.age].join(" "))
					],
					cases: [
						m.dist,
						m.id,
						...aCocher ? [coche({
							id: m.id,
							nom: m.nom + (m.age ? " [" + m.age + "]" : "")
						})] : [],
						nomComplet(el("a", {
							href: "javascript:PVM(" + Number(m.id) + ")",
							textContent: m.nom + (m.age ? " [" + m.age + "]" : "")
						}), "monstre", [ligne(blessure(etats[m.id])[0], maitres.has(m.id) ? (etats[m.id] ? "| " : "") + "appartenant à " + maitres.get(m.id) : null, lien([m.nom, m.age], m.id))], proies.get(m.id)),
						vuLe(m, !aCocher),
						m.pos_x,
						m.pos_y,
						m.pos_n
					]
				})));
			};
		},
		// À côté des boutons de Mountyzilla, au-dessus du tableau : pour les admins de la coterie
		async echo() {
			const titre = document.querySelector("#trolls label.lbl-toggle");
			return () => {
				var _titre$querySelector2, _moi$coteries$find4;
				titre === null || titre === void 0 || (_titre$querySelector2 = titre.querySelector("[data-sciz=\"echo\"]")) === null || _titre$querySelector2 === void 0 ? void 0 : _titre$querySelector2.remove();
				if (!titre || !(moi === null || moi === void 0 || (_moi$coteries$find4 = moi.coteries.find((c) => c.id === coterie)) === null || _moi$coteries$find4 === void 0 ? void 0 : _moi$coteries$find4.admin)) return;
				const nom = choix === "trolls" ? "Annuler l'écho" : "Laisser un écho à des trõlls";
				const b = el("span", {}, el("button", {
					type: "button",
					className: "mh_form_submit",
					title: nom,
					ariaLabel: nom,
					innerHTML: dessinPlein(ICONE_ECHOS, 16),
					style: "margin-left: 5px; padding: 1px 6px; vertical-align: middle; cursor: pointer;" + (choix ? " background: #8a0000; color: #fff;" : "")
				}));
				b.dataset.sciz = "echo";
				b.addEventListener("click", (e) => {
					e.preventDefault();
					e.stopPropagation();
					choisit(choix !== "trolls" && "trolls");
				});
				titre.append(b);
			};
		},
		// Rien n'est chargé tant que le joueur ne l'ouvre pas ; son choix est gardé.
		// Une position sans zoom : la page s'ouvre de près sur le trõll, avec les filtres de son dernier passage
		async carte() {
			const cible = document.getElementById("monstres");
			const ici = position();
			if (!cible || !ici) return;
			return () => avant(document.querySelector("[data-sciz=\"echos\"]") || cible, "carte", String(coterie), STYLE_CASE + STYLE_BLOC + ".cadre { height: 780px; overflow: hidden; } @media (pointer: coarse) { .cadre { height: min(780px, 70vh); } } iframe { display: block; width: 125%; height: 125%; border: 0; transform: scale(.8); transform-origin: 0 0; } details { margin-bottom: 14px; }", () => {
				const d = el("details", {}, el("summary", {}, logo(), "Carte"));
				const montre = () => {
					if (d.open && !d.querySelector("iframe")) d.append(el("div", { className: "cadre" }, el("iframe", {
						allow: "clipboard-write",
						src: SCIZ + "/carte/" + coterie + "?" + new URLSearchParams({
							x: ici.x,
							y: ici.y
						}) + "#" + new URLSearchParams({
							j: jetons()[troll],
							r: lit("carte.filtres", ""),
							z: lit("carte.zones", "")
						}),
						title: "Carte SCIZ"
					})));
				};
				d.addEventListener("toggle", () => {
					ecrit("carte", d.open);
					montre();
				});
				d.open = lit("carte", false);
				montre();
				return [d];
			});
		},
		tresors: (demande) => objets(demande, "tresors", (t) => [
			t.nom,
			t.templates,
			t.mithril ? "en Mithril" : "",
			t.effet
		]),
		champignons: (demande) => objets(demande, "champignons", (c) => [c.nom, c.qualite]),
		async lieux(demande) {
			var _table2;
			const ici = position();
			if (!((_table2 = table("lieux")) === null || _table2 === void 0 ? void 0 : _table2.rows.length)) return;
			const corps = { portails: refs("lieux") };
			if (ici) corps.pieges = {
				x: ici.x,
				y: ici.y,
				n: ici.n,
				h: ici.vueH,
				v: ici.vueV
			};
			const d = await demande("vue", corps);
			if (!d) return;
			return () => {
				const portails = new Map((d.portails || []).map((p) => [p.id, p]));
				const presents = new Set();
				for (const tr of lignes("lieux")) {
					presents.add(ref(tr));
					const p = portails.get(ref(tr));
					if (p && p.pos_x_dst !== null) pose(caseNom(tr), "portail", String(p.id), () => [ligne("vers " + p.pos_x_dst + " / " + p.pos_y_dst + " / " + p.pos_n_dst + " | créé le " + quand(p.creation) + (p.owner_nom ? " par " + p.owner_nom : ""), logo())]);
					const piege = (d.pieges || []).find((x) => x.id === ref(tr));
					// Une sortie ne dit pas d'où elle vient ; un autre numéro que celui déjà vu là : un autre portail
					const pos = [
						"x",
						"y",
						"n"
					].map((c) => {
						var _tr$querySelector2;
						return Number((_tr$querySelector2 = tr.querySelector("td." + c)) === null || _tr$querySelector2 === void 0 ? void 0 : _tr$querySelector2.textContent);
					}).join();
					const venue = nomDe(tr) === "Sortie de Portail" && (d.sorties || []).find((v) => {
						var _v$sortie;
						return [
							v.xd,
							v.yd,
							v.nd
						].join() === pos && ((_v$sortie = v.sortie) !== null && _v$sortie !== void 0 ? _v$sortie : ref(tr)) === ref(tr);
					});
					if (venue) pose(caseNom(tr), "portail", "depuis" + [
						venue.x,
						venue.y,
						venue.n,
						venue.creation
					], () => [ligne("depuis " + venue.x + " / " + venue.y + " / " + venue.n + " | créé le " + quand(venue.creation) + (venue.createur ? " par " + venue.createur : ""), logo())]);
					else if (!p && !piege) retire(caseNom(tr), "portail");
					if (piege) pose(caseNom(tr), "portail", piege.id + "|" + piege.degats, () => [ligne("posé le " + piege.creation_datetime + (piege.owner_nom ? " par " + piege.owner_nom : "") + " | MM " + piege.mm + (piege.degats ? " | DEG " + piege.degats : ""), logo())]);
				}
				const pieges = [...d.pieges || [], ...d.pieges_vus || []].filter((p) => !presents.has(p.id)).map((p) => ({
					...p,
					dist: distance(ici, {
						x: p.pos_x,
						y: p.pos_y,
						n: p.pos_n
					})
				})).sort((a, b) => a.dist - b.dist);
				bloc("lieux", "pieges", "Pièges connus de la coterie (" + pieges.length + ")", true, [
					"Dist.",
					"Réf.",
					"Nom",
					"MM",
					"Dégâts",
					"Posé ou vu",
					"X",
					"Y",
					"N"
				], pieges.map((p) => ({
					cle: [
						p.id,
						p.dist,
						p.degats,
						p.vu_le
					],
					cases: [
						p.dist,
						p.id,
						el("span", {
							className: "danger",
							textContent: p.nom || "Piège à " + p.type
						}),
						p.mm,
						p.degats,
						p.vu_le ? "Vu" + (p.vu_par ? " par " + p.vu_par : "") + " le " + p.vu_le : "Posé" + (p.owner_nom ? " par " + p.owner_nom : "") + (p.creation_datetime ? " le " + p.creation_datetime : ""),
						p.pos_x,
						p.pos_y,
						p.pos_n
					]
				})));
			};
		}
	};
	async function objets(demande, bloc, champs) {
		if (!lignes(bloc).length) return;
		const d = await demande("vue", { [bloc]: refs(bloc) });
		if (!d) return;
		return () => {
			const connus = new Map(d[bloc].map((o) => [o.id, o]));
			for (const tr of lignes(bloc)) {
				const texte = champs(connus.get(ref(tr)) || {}).filter(Boolean).join(" | ");
				if (texte) pose(caseNom(tr), "objet", ref(tr) + texte, () => [ligne(texte, logo())]);
				else retire(caseNom(tr), "objet");
			}
		};
	}
	// ---------- Événements
	// Le trõll ou le monstre dont la page montre les événements
	const etre = !estEvenements ? 0 : Number(new URLSearchParams(location.search).get("ai_IDPJ")) || (/^Play_/.test(page) ? troll : 0);
	async function evenements(demande) {
		const lus = [...document.querySelectorAll("#events tbody tr")].map((tr) => {
			var _tr$querySelector3;
			return {
				tr,
				...heure((_tr$querySelector3 = tr.querySelector("td.eventDate, td")) === null || _tr$querySelector3 === void 0 ? void 0 : _tr$querySelector3.textContent),
				ids: [...tr.querySelectorAll("a[href*=\"PVT(\"], a[href*=\"PVM(\"]")].map((a) => {
					var _exec;
					return Number((_exec = /\((\d+)\)/.exec(a.getAttribute("href"))) === null || _exec === void 0 ? void 0 : _exec[1]);
				})
			};
		}).filter((l) => l.ms);
		if (!etre || !lus.length) return;
		const d = await demande("evenements", {
			etre,
			heures: [...new Set(lus.map((l) => l.texte))].sort()
		});
		if (!d) return;
		return () => {
			associe(lus, d.evenements).forEach((liste, i) => {
				const td = lus[i].tr.lastElementChild;
				if (!liste.length || !lus[i].tr.isConnected) return;
				const textes = liste.map((e) => String(e.message).replace(/^\d\d\/\d\d\/\d\d \d\dh\d\d(:\d\d)? /, ""));
				pose(td, "evenement", textes.join("\n"), () => liste.map((e, k) => {
					const [titre, ...suite] = textes[k].split("\n").filter((l) => !/^\s*Blason\b/i.test(l));
					const riche = resultat(titre);
					// La cible de cette ligne du jeu : en gras, visible sans déplier, puis à sa place dans la liste
					const cible = concernee(textes[k], lus[i].ids);
					const gras = (t) => el("b", { textContent: t });
					return ligne(icone(e.icon), el("span", { className: "texte" }, suite.length ? detail(cible ? [
						riche,
						" | ",
						gras(cible.slice(2))
					] : riche, ...suite.map((l) => el("div", {}, l === cible ? gras(l) : l))) : riche), e.mail && boutonMail(e.mail, etre), k === 0 && logo());
				}));
				// SCIZ seul : le texte du jeu est caché, pas retiré ; une ligne inconnue de SCIZ le garde
				if (mode === 1 && !td.hasAttribute("data-sciz-seul")) {
					const { fontSize } = getComputedStyle(td);
					const ajout = [...td.children].find((c) => c.dataset.sciz === "evenement");
					Object.assign(ajout.style, {
						fontSize,
						lineHeight: "normal"
					});
					td.setAttribute("data-sciz-seul", "");
				}
			});
		};
	}
	// ---------- Les échos, au-dessus des événements de la page d'accueil du jeu (lecture seule)
	async function accueil() {
		var _moi$coteries$find5;
		const table = page === "Play_news.php" && document.getElementById("events");
		if (!table || !Number.isInteger(moi === null || moi === void 0 || (_moi$coteries$find5 = moi.coteries.find((c) => c.id === coterie)) === null || _moi$coteries$find5 === void 0 ? void 0 : _moi$coteries$find5.echos)) return;
		// « attend » : invisible tant que la page n'a pas dit qu'il y a au moins un écho
		return () => avant(table, "echos", String(coterie), STYLE_CASE + STYLE_BLOC + "iframe { display: block; width: 100%; height: 0; border: 0; } details { margin: 10px 0; text-align: left; } .attend { height: 0; margin: 0; border: 0; overflow: hidden; visibility: hidden; }", () => {
			const d = el("details", {}, el("summary", {}, logo(), "Échos"));
			const montre = () => {
				if (!d.open || d.querySelector("iframe")) return;
				d.className = "attend";
				d.append(cadreAccueil = ecoute(el("iframe", {
					title: "Échos",
					src: SCIZ + "/echos?lecture=1&c=" + coterie + "#" + new URLSearchParams({ j: jetons()[troll] })
				})));
			};
			d.addEventListener("toggle", () => {
				ecrit("accueil", d.open);
				montre();
				relisEchos();
			});
			d.open = lit("accueil", true);
			montre();
			return [d];
		});
	}
	// ---------- Fiche d'un trésor
	async function tresor(demande) {
		const id = Number(new URLSearchParams(location.search).get("id_tresor"));
		if (!id) return;
		const d = await demande("vue", { tresors: [id] });
		const t = d === null || d === void 0 ? void 0 : d.tresors[0];
		const cible = document.querySelector(".view h1, .view h2, .view h3, main h2, h1, h2, h3") || document.body;
		const texte = t ? [
			t.nom,
			t.templates,
			t.mithril ? "en Mithril" : "",
			t.effet
		].filter(Boolean).join(" | ") : "";
		if (texte) return () => pose(cible, "objet", id + texte, () => [ligne(texte, logo())]);
	}
	// ---------- Affichage, et réaffichage quand le jeu ou une autre extension refait un tableau
	let tour = 0;
	let rappelee = null;
	const rafraichit = suivi(async () => {
		const ce = ++tour;
		if (coterie === null || masque) return;
		const lectures = estVue ? Object.values(VUE) : estTresor ? [tresor] : [accueil, evenements];
		const joue = (lecture) => Promise.all(lectures.map(async (t) => {
			try {
				const affiche = await t(lecture);
				// La coterie a changé ou tout a été masqué entre-temps : ne rien poser de l'ancien choix
				if (affiche && ce === tour) affiche();
				if (montree && !montree.isConnected && !fixee) fermeBulle();
			} catch (e) {
				console.error("SCIZ", e);
			}
		}));
		if (rappelee !== coterie) {
			rappelee = coterie;
			await joue(souvenir);
		}
		if (ce === tour) await joue(demande);
	});
	const observateur = new MutationObserver((mutations) => {
		const deNous = (n) => {
			var _n$dataset;
			return (_n$dataset = n.dataset) === null || _n$dataset === void 0 ? void 0 : _n$dataset.sciz;
		};
		if (mutations.every((m) => [...m.addedNodes, ...m.removedNodes].every(deNous))) return;
		clearTimeout(attente);
		attente = setTimeout(() => {
			attente = 0;
			rafraichit();
		}, 150);
		signale();
	});
	const zones = estVue ? [
		"monstres",
		"trolls",
		"tresors",
		"champignons",
		"lieux"
	] : ["events"];
	zones.map((id) => document.getElementById(id)).filter(Boolean).forEach((z) => observateur.observe(z, {
		childList: true,
		subtree: true
	}));
	document.addEventListener("scroll", () => {
		if (!fixee) fermeBulle();
	}, { passive: true });
	function change() {
		fermeBulle();
		nettoie();
		if (estVue) ajusteTrolls();
		rafraichit();
	}
	function changeCoterie(id) {
		coterie = id;
		message = "";
		change();
		panneau();
	}
	// Choisie dans une autre fenêtre ou un autre cadre du jeu : celle-ci suit
	window.addEventListener("storage", (e) => {
		const id = e.key === "sciz.coteries" ? lit("coteries", {})[troll] : coterie;
		if (id !== coterie && (moi === null || moi === void 0 ? void 0 : moi.coteries.some((c) => c.id === id))) changeCoterie(id);
	});
	// ---------- La carte SCIZ : intégrée dans « Ma Vue », et dans le menu des vues 2D de Mountyzilla s'il est là
	const CARTE = "Carte SCIZ";
	function carte() {
		const ici = position();
		const limite = (id, defaut) => {
			var _document$getElementB2;
			const v = parseInt((_document$getElementB2 = document.getElementById(id)) === null || _document$getElementB2 === void 0 ? void 0 : _document$getElementB2.value, 10);
			return v >= 0 ? v : defaut;
		};
		window.open(SCIZ + cheminCarte(limite("MZvueExtMaxH", ici === null || ici === void 0 ? void 0 : ici.vueH), limite("MZvueExtMaxV", ici === null || ici === void 0 ? void 0 : ici.vueV)), "_blank", "noopener");
	}
	function cheminCarte(h, v) {
		const ici = position();
		const q = ici ? "?" + new URLSearchParams({
			x: ici.x,
			y: ici.y,
			z: 2 * h + 1,
			n0: Math.max(-110, ici.n - v),
			n1: Math.min(0, ici.n + v)
		}) : "";
		return "/carte" + (coterie === null ? "" : "/" + coterie) + q;
	}
	function boutonCarte() {
		const b = el("input", {
			type: "button",
			className: "mh_form_submit",
			value: "Voir"
		});
		b.addEventListener("click", carte);
		metDans(document.getElementById("viewForm"), b);
	}
	function vue2D() {
		const s = document.getElementById("selectVue2D");
		if (!s || [...s.options].some((o) => o.value === CARTE)) return;
		s.append(el("option", {
			value: CARTE,
			textContent: CARTE
		}));
		if (lit("vue2d", false)) {
			s.value = CARTE;
			boutonCarte();
		}
	}
	if (estVue) {
		// Avant Mountyzilla, qui garderait en mémoire un choix qu'il ne connaît pas et retirerait ensuite tout son menu
		document.addEventListener("change", (e) => {
			if (e.target.id !== "selectVue2D") return;
			const nous = e.target.value === CARTE;
			ecrit("vue2d", nous);
			if (nous) {
				e.stopImmediatePropagation();
				boutonCarte();
			}
		}, true);
		const titre = document.getElementById("MHTitreH2");
		if (titre) new MutationObserver(vue2D).observe(titre.parentNode, { childList: true });
		vue2D();
	}
	// ---------- La chauve-souris et son panneau
	const TAILLE = 60;
	const hote = el("div", { id: "sciz-extension" });
	const ombre = hote.attachShadow({ mode: "open" });
	const chauve = el("button", {
		id: "chauve",
		type: "button",
		title: "SCIZ",
		ariaLabel: "SCIZ",
		ariaExpanded: "false"
	}, el("img", {
		src: SCIZ + "/static/sciz-logo-quarter.png",
		alt: "",
		draggable: false
	}), el("img", {
		src: SCIZ + "/static/troll-mh.png",
		alt: "",
		draggable: false,
		className: "mh"
	}));
	const boite = el("div", {
		id: "panneau",
		role: "dialog",
		ariaLabel: "Réglages SCIZ",
		hidden: true
	});
	const bulle = el("div", {
		id: "bulle",
		role: "tooltip",
		hidden: true
	});
	const pastille = el("span", {
		id: "pastille",
		hidden: true
	});
	const ailleurs = el("span", {
		id: "ailleurs",
		hidden: true
	});
	chauve.append(pastille, ailleurs);
	const onglets = el("div", {
		id: "onglets",
		role: "region",
		ariaLabel: "Fenêtres SCIZ réduites",
		hidden: true
	});
	const barre = el("div", {
		id: "barre",
		hidden: true,
		role: "region",
		ariaLabel: "Trõlls choisis pour un écho"
	});
	ombre.append(el("style", { textContent: `
    :host { all: initial; }
    * { box-sizing: border-box; font-family: ${POLICE}; }
    [hidden] { display: none !important; }
    #chauve { position: fixed; z-index: 2147481000; width: ${TAILLE}px; height: ${TAILLE}px; padding: 4px; border: 2px solid #33261c; border-radius: 50%;
      background: ${PARCHEMIN}; box-shadow: 0 1px 5px rgba(0,0,0,.5); cursor: grab; touch-action: none; display: flex; align-items: center; justify-content: center; }
    #chauve img { width: 100%; pointer-events: none; }
    #chauve.alerte { border-color: #a3140c; } #chauve.masque img { opacity: .3; filter: grayscale(1); }
    #chauve .mh { display: none; }
    /* Échos non lus : clignote jusqu'à leur lecture, s'arrête sous la souris */
    #chauve.nonlus { border-color: #b00000; box-shadow: 0 0 0 4px rgba(208,0,0,.75), 0 0 14px 6px rgba(208,0,0,.6); animation: halo 1.2s ease-in-out infinite; }
    #chauve.nonlus.loin { --halo: #6fa8dc; border-color: #17507a; box-shadow: 0 0 0 4px rgba(30,96,145,.75), 0 0 14px 6px rgba(30,96,145,.6); }
    #chauve.nonlus #pastille, #chauve.nonlus #ailleurs { animation: bat 1.2s ease-in-out infinite; }
    #chauve.nonlus:hover, #chauve.nonlus:hover #pastille, #chauve.nonlus:hover #ailleurs { animation: none; }
    @keyframes halo { 50% { background-color: var(--halo, #ff5a4a); background-blend-mode: multiply; box-shadow: 0 0 0 0 rgba(208,0,0,0); } }
    @keyframes bat { 50% { transform: scale(1.45); } }
    @media (prefers-reduced-motion: reduce) { #chauve.nonlus, #chauve.nonlus #pastille, #chauve.nonlus #ailleurs { animation: none; } }
    #chauve.deux img { position: absolute; width: 54%; right: 5%; bottom: 17%; }
    #chauve.deux .mh { display: block; width: 44%; left: 11%; top: 11%; right: auto; bottom: auto; }
    #chauve.deux::after { content: ''; position: absolute; top: 0; right: 0; bottom: 0; left: 0; border-radius: 50%; pointer-events: none; background: linear-gradient(to bottom right, transparent calc(50% - 1px), #33261c calc(50% - 1px), #33261c calc(50% + 1px), transparent calc(50% + 1px)); }
    #chauve:focus-visible, #panneau :focus-visible { outline: 3px solid #1c62b8; outline-offset: 1px; }
    #panneau { position: fixed; z-index: 2147483001; background: ${PARCHEMIN}; color: #221a15; border: 2px solid #33261c; border-radius: 6px; box-shadow: 0 3px 12px rgba(0,0,0,.45); font-size: 12px; line-height: 1.3; }
    #panneau { width: 240px; max-width: calc(100vw - 16px); max-height: calc(100vh - 16px); overflow: auto; padding: 9px; }
    #bulle { position: fixed; z-index: 2147483002; pointer-events: none; background: ${PARCHEMIN}; color: #221a15; border: 2px solid #33261c; border-radius: 6px; box-shadow: 0 3px 12px rgba(0,0,0,.45);
      width: 410px; max-width: calc(100vw - 16px); max-height: calc(100vh - 8px - var(--pied, 0px)); overflow: hidden; padding: 8px 10px; font-size: 11px; line-height: 1.25; }
    .entete, .clic { margin: -8px -10px 8px; padding: 3px 10px; background: ${ENTETE}; font-size: 11px; font-weight: bold; border-bottom: 1px solid #33261c; }
    .clic { margin: 8px -10px -8px; font-weight: normal; border-bottom: 0; border-top: 1px solid #33261c; } .clic b { color: #8a0000; }
    #bulle.fixee { pointer-events: auto; overflow: auto; } .outils { display: none; } .fixee .outils { display: flex; gap: 5px; align-items: center; }
    .entete { display: flex; justify-content: space-between; gap: 10px; align-items: center; } .fixee .entete { cursor: move; touch-action: none; user-select: none; position: sticky; top: -8px; }
    .outils a, .outils button { display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 20px; box-sizing: border-box; border: 0; border-radius: 4px; padding: 0; background: none; color: #8a0000; cursor: pointer; }
    .outils a:hover, .outils button:hover { background: rgba(138,0,0,.14); }
    .outils .ferme, .outils .ferme:hover { font-size: 18px; line-height: 1; background: #8a0000; color: #fff; } .outils :focus-visible { outline: 3px solid #1c62b8; outline-offset: 1px; }
    #bulle p { margin: 0; } .titre { font-size: 13px; color: #8a0000; } small { display: block; margin-top: 6px; opacity: .8; white-space: pre-line; }
    .echo-proie { margin-top: 8px; padding-top: 8px; border-top: 1px dotted #a3967a; } .echo-proie p { margin: 3px 0; white-space: pre-line; overflow-wrap: anywhere; }
    .echo-proie button { display: inline-flex; align-items: center; justify-content: center; width: 26px; height: 26px; margin: 2px 2px 0 0; padding: 0; border: 0; border-radius: 50%; background: none; color: #b00020; cursor: pointer; } .echo-proie button:hover:enabled, .echo-proie button:focus-visible { background: rgba(176,0,32,.14); } .echo-proie button:disabled { opacity: .3; cursor: default; }
    .champs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px 10px; margin-top: 6px; white-space: pre-line; overflow-wrap: anywhere; }
    .capas { margin-top: 6px; white-space: pre-line; } .capas summary { cursor: pointer; font-weight: bold; color: #8a0000; } .capas > div { margin-top: 5px; }
    .compare { width: 100%; margin-top: 6px; border-collapse: collapse; } .compare th, .compare td { text-align: left; padding: 0 8px 0 0; border-top: 1px dotted #a3967a; } .compare thead th { border: 0; }
    #bulle pre { margin: 6px 0 0; font: 11px/1.35 monospace; white-space: pre-wrap; overflow-wrap: anywhere; } #bulle:has(pre) { width: 560px; }
    #bulle:has(.long) { width: 760px; font-size: 11px; } #bulle:has(.long) .champs { grid-template-columns: repeat(6, 1fr); } .long { columns: 2; column-gap: 14px; }
    p { margin: 0 0 8px; } .erreur { color: #a3140c; }
    .champ { display: block; margin-bottom: 8px; } select { width: 100%; margin-top: 2px; padding: 3px; font-size: 12px; }
    .grand { width: 100%; padding: 6px; border: 0; border-radius: 4px; background: #8a0000; color: #fff; font-size: 13px; cursor: pointer; }
    .site { float: right; margin: -4px -4px 4px 8px; padding: 4px; line-height: 0; } .site img { width: 36px; height: auto; }
    .pied { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 10px; padding-top: 8px; border-top: 1px solid #33261c; }
    .pied a { color: #8a0000; font-size: 13px; text-decoration: underline; cursor: pointer; }
    #ailleurs { right: auto !important; left: -7px; background: #17507a !important; }
    #pastille, #ailleurs { position: absolute; top: -7px; right: -7px; min-width: 21px; height: 21px; padding: 0 5px; border-radius: 99px; background: #b00000; color: #fff; border: 1px solid #fff; font: bold 12px/19px sans-serif; text-align: center; cursor: pointer; }
    .fenetre { position: fixed; top: 6px; right: 6px; bottom: 34px; left: 6px; display: flex; flex-direction: column; border: 2px solid #33261c; border-radius: 6px; background: ${PARCHEMIN}; color: #221a15; box-shadow: 0 3px 16px rgba(0,0,0,.5); overflow: hidden; outline: 0; }
    .cadre { flex: 1; overflow: hidden; } .cadre iframe { display: block; width: 100%; height: 100%; border: 0; }
    #bulle.plein { top: 6px !important; right: 6px !important; bottom: 34px !important; left: 6px !important; width: auto; max-width: none; max-height: none; } .plein .entete { cursor: default !important; }
    #onglets { position: fixed; z-index: 2147482900; left: 8px; bottom: 0; max-width: calc(100vw - 16px); display: flex; flex-wrap: wrap-reverse; gap: 4px; pointer-events: none; }
    #onglets > span { display: flex; pointer-events: auto; background: ${ENTETE}; border: 2px solid #33261c; border-bottom: 0; border-radius: 6px 6px 0 0; box-shadow: 0 -1px 6px rgba(0,0,0,.35); }
    #onglets button { height: 24px; border: 0; background: none; color: #221a15; font-size: 12px; font-weight: bold; cursor: pointer; } #onglets button:hover { color: #8a0000; }
    #onglets .nom { display: flex; align-items: center; gap: 6px; padding: 0 10px 0 8px; } #onglets .nom span { max-width: 190px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; } #onglets .logo { width: 20px; height: auto; }
    #onglets .ferme { padding: 0 9px 0 2px; font-size: 17px; } #onglets :focus-visible { outline: 3px solid #1c62b8; outline-offset: -3px; }
    .tete { flex: none; cursor: move; touch-action: none; user-select: none; display: flex; justify-content: space-between; align-items: center; height: 26px; padding: 0 5px 0 9px; background: ${ENTETE}; border-bottom: 1px solid #33261c; font-size: 12px; font-weight: bold; } .tete .outils { display: flex; gap: 5px; }
    .icone { float: right; position: relative; margin: -4px 0 4px 8px; padding: 4px; border: 0; border-radius: 4px; background: none; color: #8a0000; cursor: pointer; } .icone:hover { background: rgba(138,0,0,.14); }
    .icone span { position: absolute; top: -4px; right: -5px; min-width: 16px; padding: 0 3px; border-radius: 99px; background: #b00000; color: #fff; border: 1px solid #fff; font: bold 11px/16px sans-serif; text-align: center; box-sizing: border-box; }
    .titres { list-style: none; margin: 0 0 8px; padding: 0; max-height: 40vh; overflow: auto; border: 1px solid #b09a78; border-radius: 4px; }
    .titres li + li { border-top: 1px solid #d3c4a5; }
    .titres button { display: block; width: 100%; padding: 6px 8px; border: 0; background: none; color: inherit; font: 12px/1.3 sans-serif; text-align: left; overflow-wrap: anywhere; cursor: pointer; }
    .titres button:hover, .titres button:focus-visible { background: rgba(138,0,0,.12); } .titres .neuf { font-weight: bold; } .titres .neuf::before { content: ''; display: inline-block; width: 8px; height: 8px; margin-right: 6px; border-radius: 99px; background: #b00000; }
    .grand.ailleurs { background: #17507a; }
    .invitation { margin-bottom: 8px; padding: 7px; border: 2px solid #17507a; border-radius: 4px; } .invitation p { margin: 0 0 5px; overflow-wrap: anywhere; } .invitation .desc { max-height: 80px; overflow: auto; white-space: pre-line; }
    .invitation label { display: flex; align-items: center; gap: 6px; padding: 2px 0; } .invitation input { margin: 0; }
    .reponses { display: flex; gap: 6px; margin-top: 6px; } .reponses .grand.grand { margin: 0; } .reponses .grand:disabled { opacity: .5; }
    .grand + .grand { margin-top: 6px; } .second { background: #6b5a45 !important; }
    #retrait { width: 340px; max-width: calc(100vw - 24px); padding: 12px; background: ${PARCHEMIN}; color: #221a15; border: 2px solid #33261c; border-radius: 6px; font-size: 13px; } #retrait::backdrop { background: rgba(0,0,0,.45); } #retrait p { margin: 6px 0 10px; } #retrait button:disabled { opacity: .5; }
    #barre { position: fixed; z-index: 2147483001; left: 50%; bottom: 44px; transform: translateX(-50%); display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; align-items: center; max-width: calc(100vw - 16px); padding: 6px 9px; background: ${PARCHEMIN}; color: #221a15; border: 2px solid #33261c; border-radius: 6px; box-shadow: 0 3px 12px rgba(0,0,0,.45); font-size: 12px; }
    #barre label { display: flex; align-items: center; gap: 4px; } #barre [role="alert"] { color: #8a0000; font-weight: bold; }
    #barre .pour summary { max-width: 260px; padding: 3px 8px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; background: rgba(255,255,255,.45); border: 1px solid #33261c; border-radius: 4px; cursor: pointer; }
    #barre .liste { position: absolute; left: 50%; transform: translateX(-50%); bottom: calc(100% + 4px); box-sizing: border-box; width: 250px; max-width: calc(100vw - 40px); max-height: min(320px, 55vh); overflow: auto; padding: 6px 9px; background: ${PARCHEMIN}; border: 2px solid #33261c; box-shadow: 0 3px 12px rgba(0,0,0,.45); border-radius: 6px; } #barre .liste label { padding: 3px 0; cursor: pointer; } #barre .liste label[hidden] { display: none; } #barre .liste input[type="search"] { box-sizing: border-box; width: 100%; margin-bottom: 4px; padding: 4px; font-size: 12px; }
    #barre button { padding: 4px 9px; border: 0; border-radius: 4px; background: #8a0000; color: #fff; font-size: 12px; cursor: pointer; } #barre button:disabled { opacity: .5; cursor: default; }
` }), chauve, boite, bulle, onglets, barre);
	// Dans une page d'un autre site, sciz.fr n'a pas sa session : l'aperçu reçoit le jeton de lecture de l'extension,
	// après le # pour qu'il ne parte ni au serveur ni dans ses journaux
	function dansEcran(e, x, y) {
		// Sans la barre de défilement ; la pastille de la chauve-souris dépasse de son bord
		e.style.left = Math.max(4, Math.min(x, document.documentElement.clientWidth - e.offsetWidth - (e === chauve ? 10 : 4))) + "px";
		e.style.top = Math.max(4, Math.min(y, innerHeight - hautFixe("#footer") - e.offsetHeight - 4)) + "px";
	}
	// Design Mobile du jeu : menu fixe en haut, « Activer » et « Logout » fixes en bas ; ne jamais les couvrir
	const hautFixe = (quoi) => {
		const e = document.querySelector(quoi);
		return e && /fixed|sticky/.test(getComputedStyle(e).position) ? e.offsetHeight : 0;
	};
	// La position est gardée depuis le bord droit : elle reste bonne si la fenêtre change de largeur
	function place() {
		var _document$querySelect3;
		onglets.style.bottom = hautFixe("#footer") + "px";
		hote.style.setProperty("--pied", onglets.style.bottom);
		const p = lit("position." + page);
		if (p) return dansEcran(chauve, innerWidth - p.droite, p.haut);
		// Par défaut : en haut à droite, au-dessus de [Refresh] [Logout] ; à leur gauche s'il n'y a pas la place
		const r = (_document$querySelect3 = document.querySelector("a[href$=\"TurnStart.php\"]")) === null || _document$querySelect3 === void 0 ? void 0 : _document$querySelect3.getBoundingClientRect();
		const dessus = !r || r.top + scrollY >= TAILLE + 8;
		dansEcran(chauve, dessus ? innerWidth : r.left - TAILLE - 10, r ? dessus ? r.top + scrollY - TAILLE - 4 : 4 : hautFixe("body > nav > .level1") + 4);
	}
	function ouvre(oui) {
		boite.hidden = !oui;
		chauve.ariaExpanded = String(oui);
		if (!oui) return;
		const r = chauve.getBoundingClientRect();
		dansEcran(boite, r.right - boite.offsetWidth, r.bottom + 6 + boite.offsetHeight > innerHeight ? r.top - boite.offsetHeight - 6 : r.bottom + 6);
	}
	// ---------- Fenêtres : la carte et les échos (pages de sciz.fr), les fiches gardées ouvertes. Réduites, elles sont des
	// onglets en bas. Le jeu recharge la page à chaque action : leur état est gardé le temps de l'onglet du navigateur.
	// Les fiches du jeu ouvertes à part ont le leur, sinon elles montreraient les fenêtres de la page qui les a ouvertes.
	const CLE_FENETRES = "sciz.fenetres." + troll + (/^Play_/.test(page) ? "" : "." + page);
	const fenetres = {
		coterie: null,
		liste: []
	};
	try {
		Object.assign(fenetres, JSON.parse(sessionStorage.getItem(CLE_FENETRES)));
	} catch {}
	// Une seule fenêtre ouverte à la fois : les autres deviennent des onglets
	function seule(f) {
		if (fixee && fixee !== f) fermeBulle();
		for (const x of fenetres.liste) if (x !== f) x.reduite = true;
	}
	// La carte n'est plus une fenêtre : oublie celles d'avant
	fenetres.liste = fenetres.liste.filter((f) => f.cle !== "carte");
	function gardeFenetres() {
		try {
			sessionStorage.setItem(CLE_FENETRES, JSON.stringify(fenetres));
		} catch {}
	}
	const retientPlace = (f, e) => {
		if (f.plein) return;
		const r = e.getBoundingClientRect();
		Object.assign(f, {
			x: r.left,
			y: r.top
		});
		gardeFenetres();
	};
	// Une page n'est chargée qu'à sa première ouverture, puis reste en place : réduire ne perd rien
	const cadres = new Map();
	let dessus = 2147482e3;
	const PAGES = { echos: {
		titre: "Échos",
		chemin: () => "/echos?c=" + coterie,
		secret: () => {
			try {
				return { e: sessionStorage.getItem("sciz.brouillon." + troll + "." + coterie) || "" };
			} catch {
				return {};
			}
		}
	} };
	function creeCadre(f, trolls, echo) {
		const { titre, chemin, secret } = PAGES[f.cle];
		const e = el("div", {
			className: "fenetre " + f.cle,
			role: "dialog",
			ariaLabel: titre + " SCIZ",
			tabIndex: -1
		});
		const tete = el("div", { className: "tete" }, el("span", { textContent: titre }), el("span", { className: "outils" }, lienSciz(chemin()), boutonReduire(() => reduit(f)), boutonFermer(() => ferme(f))));
		// Sans « clipboard-write », le navigateur interdit à la page intégrée de copier (image de la carte, noms)
		e.append(tete, el("div", { className: "cadre" }, ecoute(el("iframe", {
			title: titre,
			allow: "clipboard-write",
			src: SCIZ + chemin() + (trolls ? "&t=" + trolls.join() : "") + (echo ? "&e=" + echo : "") + "#" + new URLSearchParams({
				j: jetons()[troll],
				...secret()
			})
		}))));
		e.style.zIndex = ++dessus;
		cadres.set(f.cle, e);
		ombre.append(e);
		e.addEventListener("pointerdown", () => {
			e.style.zIndex = ++dessus;
		});
		tete.addEventListener("dblclick", (v) => {
			if (!v.target.closest("a, button")) reduit(f);
		});
	}
	// Tirer l'en-tête déplace ; un double clic n'importe où, sauf sur un bouton ou un lien, réduit
	function deplace(e, entete, f, range) {
		let saisie = null;
		let libre = false;
		e.addEventListener("pointerdown", (v) => {
			libre = !!f() && !v.target.closest("a, button, summary");
			if (!libre || !v.target.closest(entete) || f().plein) return;
			const r = e.getBoundingClientRect();
			saisie = {
				x: v.clientX - r.left,
				y: v.clientY - r.top
			};
			e.setPointerCapture(v.pointerId);
			v.preventDefault();
		});
		e.addEventListener("pointermove", (v) => {
			if (saisie) dansEcran(e, v.clientX - saisie.x, v.clientY - saisie.y);
		});
		for (const fin of ["pointerup", "pointercancel"]) e.addEventListener(fin, () => {
			if (saisie) {
				saisie = null;
				if (f()) retientPlace(f(), e);
			}
		});
		e.addEventListener("dblclick", () => {
			if (libre && f()) {
				getSelection().removeAllRanges();
				range();
			}
		});
	}
	function reduit(f) {
		var _onglets$querySelecto;
		if (f === fixee) return range(true);
		f.reduite = true;
		afficheFenetres();
		(_onglets$querySelecto = onglets.querySelector("[data-cle=\"" + f.cle + "\"]")) === null || _onglets$querySelecto === void 0 ? void 0 : _onglets$querySelecto.focus();
	}
	function oteCadre(cle) {
		var _cadres$get3;
		(_cadres$get3 = cadres.get(cle)) === null || _cadres$get3 === void 0 ? void 0 : _cadres$get3.remove();
		cadres.delete(cle);
	}
	function ferme(f) {
		oteCadre(f.cle);
		fenetres.liste = fenetres.liste.filter((x) => x !== f);
		afficheFenetres();
	}
	function rouvre(f) {
		seule(f);
		f.reduite = false;
		afficheFenetres();
		const e = cadres.get(f.cle);
		if (e) {
			e.style.zIndex = ++dessus;
		}
		if (f.cle === "echos") {
			relisEchos();
		}
		(e || bulle.querySelector(".ferme")).focus();
	}
	function boutonIcone(nom, d, nombre, onclick) {
		const b = el("button", {
			type: "button",
			className: "icone",
			title: nom,
			ariaLabel: nom,
			innerHTML: dessinPlein(d, 22),
			onclick
		});
		if (nombre) b.append(el("span", { textContent: nombre }));
		return b;
	}
	function ouvrePage(cle, trolls, echo) {
		ouvre(false);
		let f = fenetres.liste.find((x) => x.cle === cle);
		if (!f) fenetres.liste.push(f = {
			cle,
			reduite: true
		});
		if (trolls) {
			oteCadre(cle);
			creeCadre(f, trolls);
		} else if (cadres.has(cle)) ditA(cadres.get(cle).querySelector("iframe"), { sciz_vise: echo || 0 });
		else creeCadre(f, null, echo);
		rouvre(f);
	}
	function afficheFenetres() {
		const ici = moi === null || moi === void 0 ? void 0 : moi.coteries.find((c) => c.id === coterie);
		if (ici && fenetres.coterie !== coterie) {
			const autre = fenetres.coterie !== null;
			fenetres.coterie = coterie;
			if (autre) {
				if (fixee) range(false);
				fenetres.liste = fenetres.liste.filter((f) => !f.fiche && (f.cle !== "echos" || Number.isInteger(ici.echos)));
				for (const cle of [...cadres.keys()]) oteCadre(cle);
			}
		}
		const visibles = ici ? fenetres.liste : [];
		for (const [cle, e] of cadres) e.hidden = !visibles.some((f) => f.cle === cle && !f.reduite);
		for (const f of visibles) {
			if (f.reduite || f === fixee) continue;
			if (f.fiche) montreFiche(f.fiche, null, f);
			else if (!cadres.has(f.cle)) creeCadre(f);
		}
		const bas = visibles.filter((f) => f.reduite);
		onglets.hidden = masque || !bas.length;
		const cle = JSON.stringify(bas.map((f) => [f.cle, f.titre]));
		if (onglets.dataset.cle !== cle) {
			onglets.dataset.cle = cle;
			metDans(onglets, ...bas.map((f) => {
				const nom = f.titre || PAGES[f.cle].titre;
				const b = el("button", {
					type: "button",
					className: "nom",
					title: "Rouvrir : " + nom,
					onclick: () => rouvre(f)
				}, logo(), el("span", { textContent: nom }));
				b.dataset.cle = f.cle;
				return el("span", {}, b, el("button", {
					type: "button",
					className: "ferme",
					textContent: "×",
					title: "Fermer",
					ariaLabel: "Fermer " + nom,
					onclick: () => ferme(f)
				}));
			}));
		}
		gardeFenetres();
	}
	// Choisir des trõlls dans la vue : une case devant chaque membre de la coterie
	function montreChoix() {
		const n = coches.size;
		barre.hidden = !choix;
		barre.ariaLabel = choix === "proies" ? "Écho de chasse" : "Trõlls choisis pour un écho";
		if (choix === "proies") return metDans(barre, ...barreProies().filter(Boolean));
		metDans(barre, el("span", {
			ariaLive: "polite",
			textContent: n ? n + " trõll" + (n > 1 ? "s" : "") + " coché" + (n > 1 ? "s" : "") : "Cochez des trõlls de votre coterie"
		}), el("button", {
			type: "button",
			textContent: "Laisser un écho",
			disabled: !n,
			onclick: () => {
				ouvrePage("echos", [...coches]);
				choisit(false);
			}
		}), el("button", {
			type: "button",
			className: "second",
			textContent: "Annuler",
			onclick: () => choisit(false)
		}));
	}
	function choisit(oui) {
		if (choix && choix !== oui) finChoix();
		choix = oui;
		coches.clear();
		montreChoix();
		if (oui && masque) {
			masque = false;
			ecrit("masque", false);
			panneau();
		}
		rafraichit();
	}
	// Invitations à une coterie : on choisit ce qu'on partage, puis on accepte ou on refuse, comme sur sciz.fr
	const PARTAGES = {
		sharingEvents: "Mes événements",
		sharingProfile: "Mon profil",
		sharingView: "Ma vue",
		sharingInventaire: "Mon inventaire",
		sharingInventaireGuilde: "Mon inventaire de guilde"
	};
	const refus = new Set();
	let repond = false;
	async function repondInvitation(inv, accepte) {
		var _boite$querySelector;
		if (repond) return;
		repond = true;
		message = "";
		panneau();
		try {
			await appel("/api/extension/invitation/" + inv.id, {
				accepte,
				...Object.fromEntries(Object.keys(PARTAGES).map((k) => [k, !refus.has(inv.id + k)]))
			});
		} catch (e) {
			message = e.statut === 401 ? "Cette invitation n'est plus valable." : e.statut ? e.message : "SCIZ est injoignable.";
		}
		const neuf = await appel("/api/extension/moi").catch(() => null);
		repond = false;
		if (neuf) {
			moi = neuf;
			memorise("moi." + troll, moi);
		}
		panneau();
		(_boite$querySelector = boite.querySelector("select")) === null || _boite$querySelector === void 0 ? void 0 : _boite$querySelector.focus();
	}
	const invitation = (inv) => el("div", {
		className: "invitation",
		role: "group",
		ariaLabel: "Invitation : " + inv.nom
	}, el("p", {}, "Invitation à rejoindre ", el("b", { textContent: inv.nom })), inv.desc ? el("p", {
		className: "desc",
		textContent: inv.desc
	}) : null, el("p", { textContent: "Je partage :" }), ...Object.entries(PARTAGES).map(([k, nom]) => el("label", {}, el("input", {
		type: "checkbox",
		checked: !refus.has(inv.id + k),
		disabled: repond,
		onchange: (e) => {
			refus[e.target.checked ? "delete" : "add"](inv.id + k);
		}
	}), nom)), el("div", { className: "reponses" }, el("button", {
		type: "button",
		className: "grand",
		textContent: "Accepter",
		disabled: repond,
		onclick: () => repondInvitation(inv, true)
	}), el("button", {
		type: "button",
		className: "grand second",
		textContent: "Refuser",
		disabled: repond,
		onclick: () => repondInvitation(inv, false)
	})));
	function panneau() {
		chauve.classList.toggle("alerte", !moi);
		chauve.classList.toggle("masque", masque);
		chauve.classList.toggle("deux", estEvenements && mode === 0);
		chauve.title = (estEvenements ? MODES[mode] + "\n" : "") + "Double clic pour changer l'affichage";
		const ici = moi === null || moi === void 0 ? void 0 : moi.coteries.find((c) => c.id === coterie);
		const nb = (n) => n + (n > 1 ? " échos non lus" : " écho non lu");
		const enAttente = ((moi === null || moi === void 0 ? void 0 : moi.coteries) || []).filter((c) => c.echos);
		const autres = enAttente.filter((c) => c !== ici);
		const invitations = (moi === null || moi === void 0 ? void 0 : moi.invitations) || [];
		pastille.hidden = !(ici === null || ici === void 0 ? void 0 : ici.echos);
		ailleurs.hidden = !autres.length && !invitations.length;
		chauve.classList.toggle("nonlus", !!enAttente.length || !!invitations.length);
		chauve.classList.toggle("loin", !(ici === null || ici === void 0 ? void 0 : ici.echos));
		pastille.textContent = (ici === null || ici === void 0 ? void 0 : ici.echos) || "";
		ailleurs.textContent = autres.reduce((n, c) => n + c.echos, invitations.length) || "";
		pastille.title = ailleurs.title = [...enAttente.map((c) => c.nom + " : " + nb(c.echos)), ...invitations.map((i) => "Invitation : " + i.nom)].join("\n");
		if (choix && !(ici === null || ici === void 0 ? void 0 : ici.admin)) choisit(false);
		afficheFenetres();
		const connexion = el("button", {
			type: "button",
			className: "grand",
			textContent: "Se connecter à SCIZ"
		});
		connexion.addEventListener("click", () => {
			if (!window.open(SCIZ + "/api/login?ext=1", "sciz_connexion", "width=560,height=720")) {
				message = "Votre navigateur a bloqué la fenêtre de connexion.";
				panneau();
			}
		});
		const voliere = etre && moi && coterie !== null ? el("a", {
			target: "_blank",
			rel: "noopener",
			textContent: "Voir dans la Volière"
		}) : null;
		if (voliere) voliere.href = SCIZ + "/voliere?" + new URLSearchParams({
			c: coterie,
			numero: etre
		});
		const contenu = [el("a", {
			className: "site",
			href: SCIZ,
			target: "_blank",
			rel: "noopener",
			title: "Ouvrir SCIZ",
			ariaLabel: "Ouvrir SCIZ"
		}, logo()), message ? el("p", {
			className: "erreur",
			role: "alert",
			textContent: message
		}) : null];
		if (!moi) {
			contenu.push(el("p", { textContent: "SCIZ affiche dans le jeu ce que votre coterie sait. Connectez-vous une fois avec votre compte MountyHall." }), connexion);
		} else {
			var _ici$titres;
			const liste = el("select", {}, ...moi.coteries.map((c) => el("option", {
				value: c.id,
				textContent: c.nom + (c.echos ? " (" + nb(c.echos) + ")" : ""),
				selected: c.id === coterie
			})));
			const passe = (id) => {
				ecrit("coteries", {
					...lit("coteries", {}),
					[troll]: id
				});
				changeCoterie(id);
			};
			liste.addEventListener("change", () => {
				var _boite$querySelector2;
				passe(Number(liste.value));
				(_boite$querySelector2 = boite.querySelector("select")) === null || _boite$querySelector2 === void 0 ? void 0 : _boite$querySelector2.focus();
			});
			const qui = el("p", {}, el("b", { textContent: moi.nom + " (" + troll + ")" }));
			if (ici && Number.isInteger(ici.echos)) {
				contenu.push(boutonIcone("Échos" + (ici.echos ? " (" + ici.echos + " non lu" + (ici.echos > 1 ? "s" : "") + ")" : ""), ICONE_ECHOS, ici.echos, () => ouvrePage("echos")));
			}
			contenu.push(qui, ...invitations.map(invitation), el("label", { className: "champ" }, "Coterie", liste), (ici === null || ici === void 0 || (_ici$titres = ici.titres) === null || _ici$titres === void 0 ? void 0 : _ici$titres.length) ? el("ul", {
				className: "titres",
				ariaLabel: "Échos de " + ici.nom
			}, ...ici.titres.map((t) => el("li", {}, el("button", {
				type: "button",
				className: t.neuf ? "neuf" : "",
				textContent: t.titre,
				title: t.neuf ? "Non lu" : "Lire",
				onclick: () => ouvrePage("echos", null, t.id)
			})))) : null, ...autres.map((c) => el("button", {
				type: "button",
				className: "grand ailleurs",
				textContent: nb(c.echos) + " : passer à " + c.nom,
				onclick: () => {
					passe(c.id);
					ouvrePage("echos");
				}
			})));
		}
		metDans(boite, ...contenu.filter(Boolean), ...voliere ? [el("div", { className: "pied" }, voliere)] : []);
		if (!boite.hidden) ouvre(true);
	}
	let prise = null;
	chauve.addEventListener("pointerdown", (e) => {
		const r = chauve.getBoundingClientRect();
		prise = {
			dx: e.clientX - r.left,
			dy: e.clientY - r.top,
			x: e.clientX,
			y: e.clientY,
			bouge: false
		};
		chauve.setPointerCapture(e.pointerId);
	});
	chauve.addEventListener("pointermove", (e) => {
		var _prise;
		if (!prise) return;
		(_prise = prise).bouge || (_prise.bouge = Math.hypot(e.clientX - prise.x, e.clientY - prise.y) > 5);
		if (prise.bouge) {
			ouvre(false);
			dansEcran(chauve, e.clientX - prise.dx, e.clientY - prise.dy);
		}
	});
	let glisse = false;
	const lache = () => {
		glisse = !!(prise === null || prise === void 0 ? void 0 : prise.bouge);
		if (glisse) {
			const r = chauve.getBoundingClientRect();
			ecrit("position." + page, {
				droite: innerWidth - r.left,
				haut: r.top
			});
		}
		prise = null;
	};
	chauve.addEventListener("pointerup", lache);
	chauve.addEventListener("pointercancel", lache);
	// Un clic : le panneau, après le délai d'un double clic (tout de suite au clavier) ; deux : affiche ou masque les ajouts
	let clic = 0;
	chauve.addEventListener("click", (e) => {
		clearTimeout(clic);
		// Au doigt, Safari n'annonce pas les doubles appuis : un second clic pendant l'attente du premier en est un
		if (!glisse && (e.detail === 2 || clic)) {
			clic = 0;
			bascule();
		} else if (!glisse && e.detail < 2) clic = setTimeout(() => {
			clic = 0;
			ouvre(boite.hidden);
		}, e.detail ? 280 : 0);
		else clic = 0;
		glisse = false;
	});
	function bascule() {
		if (estEvenements) {
			mode = (mode + 1) % 3;
			ecrit("evenements", mode);
			masque = mode === 2;
		} else {
			masque = !masque;
			ecrit("masque", masque);
		}
		ouvre(false);
		if (masque && choix) choisit(false);
		if (masque) fenetres.liste.filter((f) => !f.reduite).forEach(reduit);
		panneau();
		change();
	}
	document.addEventListener("keydown", (e) => {
		if (e.key !== "Escape") return;
		if (!boite.hidden) {
			ouvre(false);
			chauve.focus();
		} else if (fixee) range(false);
		else if (!bulle.hidden) fermeBulle();
		else {
			const f = fenetres.liste.filter((x) => cadres.has(x.cle) && !cadres.get(x.cle).hidden).sort((a, b) => cadres.get(b.cle).style.zIndex - cadres.get(a.cle).style.zIndex)[0];
			if (f) reduit(f);
		}
	});
	// Un clic ferme la bulle fixée, sauf sur un bouton ou l'en-tête (un double clic la réduit), ou au bout d'un glissé (déplacer la bulle, choisir du texte)
	let appui = null;
	let fermeture = 0;
	bulle.addEventListener("pointerdown", (e) => {
		appui = {
			x: e.clientX,
			y: e.clientY,
			tete: !!e.target.closest(".entete")
		};
	});
	bulle.addEventListener("click", (e) => {
		clearTimeout(fermeture);
		const f = fixee;
		if (e.detail === 1 && f && !e.target.closest("a, button, summary") && !appui.tete && Math.hypot(e.clientX - appui.x, e.clientY - appui.y) < 5) fermeture = setTimeout(() => {
			if (fixee === f) range(false);
		}, 300);
	});
	// La bulle fixée se déplace par son en-tête
	deplace(bulle, ".entete", () => fixee, () => range(true));
	document.addEventListener("pointerdown", (e) => {
		if (!boite.hidden && !e.composedPath().includes(hote)) ouvre(false);
	});
	window.addEventListener("resize", () => {
		place();
		if (estVue && coterie !== null) ajusteTrolls();
		if (!boite.hidden) ouvre(true);
	});
	document.body.append(hote);
	if (estEvenements) document.head.append(el("style", { textContent: "[data-sciz-seul] { font-size: 0 !important; line-height: 0 !important; } [data-sciz-seul] > :not([data-sciz]) { display: none !important; }" }));
	panneau();
	place();
	charge();
})();
