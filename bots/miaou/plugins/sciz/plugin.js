const path = require("path");
const crypto = require("crypto");
const fetch = require("node-fetch");

const SCIZ_URL = process.env.SCIZ_URL || "https://www.sciz.fr"; // autre adresse : pour les essais
const REPONSE_MAX = 15*1000; // attente d'une réponse de sciz.fr, en ms
const PARTAGE_MAX = 60*60*1000; // durée du bouton « Partager au salon », en ms
const PARTAGES_MAX = 2000; // réponses gardées en mémoire pour ce bouton

let db, ws, prefs, webPush;

const provider = exports.provider = { // lu aussi par le plugin MountyHall
	key: "sciz",
	command: "sciz",
	botName: "SCIZ-Bot",
	botAvatar: {src:"url", key:"https://i.imgur.com/sfd9VyY.png"},
	botInfo: {
		location: "Quelque part entre un Trõll et son Zhumain",
		lang: "fr",
		description: "Je suis une chauve-souris !"
	},
	help: "Permet d'interagir avec SCIZ",
	detailedHelp: "#lang-md"
		+ "\n * `!!sciz aide` donne la liste des commandes. Vous seul voyez les réponses, un bouton permet de les partager au salon"
		+ "\n * `!!sciz register $jwt` relie cette salle à une coterie SCIZ (administrateurs)"
		+ "\n * `!!sciz unregister` supprime ce lien (administrateurs)"
};

const partages = new Map; // clé -> réponse privée que son lecteur peut partager : {user, room, content, fin}
const attentes = new Map; // clé -> demande dont sciz.fr enverra la réponse privée ici : {shoe, demande, jwt}

exports.name = "sciz";

exports.init = async function(miaou){
	db = miaou.db;
	ws = miaou.lib("ws");
	prefs = miaou.lib("prefs");
	webPush = miaou.lib("web-push");
	prefs.definePref(
		"sciz.pings",
		"rien",
		"SCIZ : me mentionner",
		[
			{ value: "rien", label: "jamais" },
			{ value: "alertes", label: "pour les alertes sur mon troll" },
			{ value: "subis", label: "pour les alertes et ce que mon troll subit" },
			{ value: "tout", label: "pour toutes les notifications de mon troll" }
		],
		{
			canBeLocal: false,
			description: "Dans les salles reliées à SCIZ. Votre troll doit être authentifié (profil MountyHall)."
		}
	);
	await miaou.requestTag({
		name: "MountyHall",
		description:
			"https://games.mountyhall.com/mountyhall/Images/Troll_accueil_1.jpg\n"
			+ "*[MountyHall](https://www.mountyhall.com) est un jeu de rôles et d'aventures"
			+ " en ligne permettant aux participants d'incarner un Troll en quête d'aventures. "
			+ "Le jeu se déroule en tour-par-tour d'une durée de 12 heures durant lesquelles"
			+ " les joueurs peuvent faire agir leur Troll en dépensant jusqu'à 6 Points d'Actions.*\n"
			+ "Donner ce tag à une salle Miaou apporte de nombreuses fonctions liées au jeu MountyHall."
	});
	await db.upgrade(exports.name, path.resolve(__dirname, "sql"));
	await db.do(initBot);
}

async function initBot(con){
	const bot = provider.bot = await con.getBot(provider.botName);
	if (provider.botAvatar.src!==bot.avatarsrc || provider.botAvatar.key!==bot.avatarkey) {
		bot.avatarsrc = provider.botAvatar.src;
		bot.avatarkey = provider.botAvatar.key;
		await con.updateUser(bot);
	}
	const info = await con.getUserInfo(bot.id);
	if (info.description!==provider.botInfo.description) await con.updateUserInfo(bot.id, provider.botInfo);
}

async function jetonDe(con, roomId){
	const row = await con.queryOptionalRow("SELECT jwt FROM sciz WHERE room=$1", [roomId], "sciz / get hook");
	return row ? row.jwt : null;
}

async function appelle(route, jwt, corps){
	const res = await fetch(SCIZ_URL + route, {
		method: "POST",
		headers: { "Authorization": jwt, "Content-Type": "application/json" },
		body: JSON.stringify(corps),
		timeout: REPONSE_MAX
	});
	if (res.status===401) throw new Error("jeton refusé");
	if (!res.ok) throw new Error("erreur " + res.status);
	return res.json();
}

/*
 * SCIZ vers Miaou : notifications, et réponses privées
 */

exports.registerRoutes = function(map){
	const route = "/" + provider.key + "-webhook";
	require("../../libs/anti-csrf.js").whitelist(route);
	map("post", route, webhook, true, true);
}

async function webhook(req, res){
	const jwt = req.headers["authorization"];
	if (!jwt || !req.body) return res.status(400).json({message: "Bad request"});
	if (req.body.reponse) {
		// Le jeton d'une salle est connu de toute la coterie : un écho privé n'est donc jamais dans la réponse à une
		// demande, sciz.fr l'envoie ici, où seule compte la demande faite par ce serveur
		const attente = attentes.get(req.body.reponse);
		if (!attente || attente.jwt!==jwt) return res.status(404).send("inconnu");
		attentes.delete(req.body.reponse);
		affiche(attente.shoe, attente.demande, String(req.body.message), !!req.body.partage);
		return res.send("ok");
	}
	res.send("");
	try {
		const events = JSON.parse(req.body.events || "[]").filter(e => e.message);
		if (!events.length) return;
		const room = await db.do(async function(con){
			const row = await con.queryOptionalRow("SELECT room FROM sciz WHERE jwt=$1", [jwt], "sciz / get room");
			return row ? con.fetchRoom(row.room) : null;
		});
		if (!room) return;
		for (const e of events) await notifie(room, e);
	} catch (err) {
		console.log("SCIZ : notification en échec", err);
	}
}

async function notifie(room, e){
	const noms = e.troll ? await db.do(con => aMentionner(con, room, e)) : [];
	// à la fin : le plugin MountyHall lit la première ligne
	const content = e.message + (noms.length ? "\n" + noms.map(n => "@" + n).join(" ") : "");
	await ws.botMessage(provider.bot, room.id, content, async function(m){
		// ceux qui sont dans la salle voient déjà la mention du message
		const absents = noms.filter(n => !ws.roomSockets(room.id).some(s => s.publicUser && s.publicUser.name===n));
		for (const nom of absents) await ws.pingUser.call(this, room, nom, m.id, provider.botName, content);
		if (absents.length) await webPush.notifyPings(this, room, m, absents);
	});
}

// joueurs authentifiés avec le troll de la notification, qui veulent cette mention et ont accès à la salle
async function aMentionner(con, room, e){
	const joueurs = await con.queryRows(
		"SELECT p.id, p.name FROM plugin_player_info i JOIN player p ON p.id=i.player"
		+ " WHERE i.plugin='MountyHall' AND i.info#>>'{troll,id}'=$1",
		[String(e.troll)],
		"sciz / joueurs du troll"
	);
	const noms = [];
	for (const j of joueurs) {
		const voulu = prefs.merge(await prefs.getUserGlobalPrefs(con, j.id))["sciz.pings"];
		if (["rien", "alertes", "subis", "tout"].indexOf(voulu) < e.niveau) continue;
		if (room.private && !await con.getAuthLevel(room.id, j.id)) continue;
		noms.push(j.name);
	}
	return noms;
}

/*
 * Commandes
 */

exports.registerCommands = function(cb){
	cb({
		name: provider.command,
		fun: onCommand,
		canBePrivate: true,
		help: provider.help,
		detailedHelp: provider.detailedHelp
	});
}

async function onCommand(ct){
	if (ct.message.id) throw new Error("Une commande SCIZ ne se modifie pas : tapez-la dans un nouveau message");
	const	shoe = ct.shoe,
		demande = ct.args || "aide",
		register = demande.match(/^register\s+(\S+)/);
	ct.silent = true; // ni enregistrée, ni montrée à la salle : comme sur Discord
	if (register) {
		shoe.checkAuth("admin");
		await this.execute(
			"INSERT INTO sciz (room, jwt) VALUES ($1, $2) ON CONFLICT (room) DO UPDATE SET jwt=$2",
			[shoe.room.id, register[1]],
			"sciz / insert or update hook"
		);
		await ws.botSendMessage(this, provider.bot, shoe.room.id, "Cette salle est maintenant reliée à SCIZ : `!!sciz aide`");
	} else if (/^unregister\b/.test(demande)) {
		shoe.checkAuth("admin");
		await this.execute("DELETE FROM sciz WHERE room=$1", [shoe.room.id], "sciz / delete hook");
		await ws.botSendMessage(this, provider.bot, shoe.room.id, "Cette salle n'est plus reliée à SCIZ");
	} else {
		shoe.checkAuth("write");
		const jwt = await jetonDe(this, shoe.room.id);
		if (!jwt) {
			affiche(shoe, demande, "Cette salle n'est reliée à aucune coterie SCIZ : `!!help !!sciz`", false);
			return;
		}
		const profil = await this.getPlayerPluginInfo("MountyHall", shoe.publicUser.id);
		const troll = profil && profil.info && profil.info.troll ? +profil.info.troll.id || 0 : 0;
		demandeSCIZ(shoe, demande, jwt, troll); // sans attendre : la connexion à la base est rendue tout de suite
	}
}

async function demandeSCIZ(shoe, demande, jwt, troll){
	const cle = crypto.randomBytes(16).toString("hex");
	attentes.set(cle, {shoe, demande, jwt});
	try {
		const rep = await appelle("/api/hook/request", jwt, {req: demande.replace(/^help\b/, "aide"), troll, cle});
		if (rep.message.length) affiche(shoe, demande, rep.message.join("\n"), true);
	} catch (err) {
		console.log("SCIZ : commande en échec", err);
		affiche(shoe, demande, "SCIZ ne répond pas à cette commande (" + err.message + ")", false);
	} finally {
		attentes.delete(cle);
	}
}

// montre une réponse à son seul demandeur, avec de quoi la partager
function affiche(shoe, demande, content, partageable){
	const m = {
		author: provider.bot.id, authorname: provider.botName, avs: provider.bot.avatarsrc, avk: provider.bot.avatarkey,
		created: Date.now()/1000|0, private: true, bot: true, room: shoe.room.id, content
	};
	if (partageable) {
		m.sciz = crypto.randomBytes(16).toString("hex");
		for (const [cle, p] of partages) { // les plus vieux d'abord
			if (partages.size<PARTAGES_MAX && p.fin>Date.now()) break;
			partages.delete(cle);
		}
		partages.set(m.sciz, {user: shoe.publicUser.id, room: shoe.room.id, content, fin: Date.now()+PARTAGE_MAX});
	}
	shoe.emit("message", m);
}

/*
 * Navigateur vers Miaou : partage, et noms proposés pendant la frappe
 */

exports.onNewShoe = function(shoe){
	let occupe = false;
	shoe.socket
	.on("sciz.partage", async function(cle){
		try {
			const p = partages.get(cle);
			if (!p || p.user!==shoe.publicUser.id || p.fin<Date.now()) throw new Error("Cette réponse ne peut plus être partagée : refaites la commande");
			if (!shoe.room || p.room!==shoe.room.id) return;
			shoe.checkAuth("write");
			partages.delete(cle); // une seule fois
			await ws.botMessage(provider.bot, p.room, p.content + "\n*Partagé par " + shoe.publicUser.name + "*");
		} catch (err) {
			shoe.error(err, "sciz.partage");
		}
	})
	.on("sciz.noms", async function(arg){
		if (occupe || !shoe.room || !arg || typeof arg.texte!=="string") return;
		occupe = true; // une recherche à la fois par joueur
		let noms = [];
		try {
			shoe.checkAuth("write");
			const jwt = await db.do(con => jetonDe(con, shoe.room.id));
			if (jwt) noms = (await appelle("/api/hook/noms", jwt, {commande: String(arg.commande), texte: arg.texte.slice(0, 60)})).noms;
		} catch (err) {
			console.log("SCIZ : noms en échec", err.message);
		}
		occupe = false;
		shoe.emit("sciz.noms", {commande: arg.commande, texte: arg.texte, noms});
	});
}
