// SCIZ dans le navigateur : propositions pendant la frappe de « !!sciz », bouton « Partager au salon »
miaou(function(ed, md, plugins, ws){

	const	COMMANDES = [
			"aide", "bestiaire", "debug", "dla", "echos", "event", "mob", "mundidey", "ping", "pv",
			"recap", "status", "troll", "register", "unregister"
		],
		AVEC_NOM = ["bestiaire", "event", "mob", "recap", "troll"],
		PAUSE = 250, // ms sans frappe avant de chercher
		noms = new Map; // commande et texte -> noms reçus

	let	minuterie, voulu;

	const cle = (commande, texte) => commande + "|" + texte.toLowerCase();

	function demande(){
		if (voulu) ws.emit("sciz.noms", voulu);
	}

	function complete(ac){
		const m = ac.args.match(/^(\w+)\s+(.*)$/);
		clearTimeout(minuterie);
		voulu = null;
		if (!m) return { matches: COMMANDES, replaced: ac.args, mustCheck: true };
		const	commande = m[1].toLowerCase(),
			texte = m[2];
		if (AVEC_NOM.indexOf(commande)<0 || /[)\]]\s*\S*$/.test(texte)) return; // nom déjà choisi
		const connus = noms.get(cle(commande, texte));
		if (connus) return { matches: connus, replaced: texte, mustCheck: false };
		voulu = {commande: commande, texte: texte};
		minuterie = setTimeout(demande, PAUSE);
	}

	function onNoms(arg){
		if (noms.size>200) noms.clear();
		noms.set(cle(arg.commande, arg.texte), arg.noms);
		if (!voulu) return;
		if (cle(voulu.commande, voulu.texte)===cle(arg.commande, arg.texte)) {
			voulu = null;
			$("#input").trigger("input"); // affiche ce qui vient d'arriver
		} else {
			demande(); // la frappe a continué pendant la recherche
		}
	}

	function bouton($c, message){
		if (!message.sciz || $c.find(".sciz-partage").length) return;
		$("<button>").addClass("small sciz-partage").text(message.partage ? "Partagé au salon" : "Partager au salon")
		.prop("disabled", !!message.partage)
		.click(function(){
			message.partage = true;
			$(this).prop("disabled", true).text("Partagé au salon");
			ws.emit("sciz.partage", message.sciz);
			return false;
		})
		.appendTo($("<div>").appendTo($c));
	}

	plugins.sciz = {
		start: function(){
			ed.registerCommandArgAutocompleter("sciz", complete);
			md.registerRenderer(bouton, true);
			ws.on("sciz.noms", onNoms);
		}
	};
});
