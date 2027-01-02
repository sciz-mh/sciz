// Styles de jeu des pages de statistiques (mêmes clés que STYLES dans modules/stats.py)
export const STYLES = [
  { cle: 'frappe', nom: 'Frappeur', pluriel: 'Frappeurs', icone: 'mace', unite: 'PV', quoi: 'PV enlevés aux cibles', devise: 'Ça cogne d\'abord, ça discute ensuite.' },
  { cle: 'tank', nom: 'Rempart', pluriel: 'Remparts', icone: 'shield', unite: 'PV', quoi: 'PV encaissés en restant debout', devise: 'Les coups, c\'est pour lui. Il en redemande.' },
  { cle: 'esquive', nom: 'Danseuse', pluriel: 'Danseuses', icone: 'fencing', unite: 'esquives', quoi: 'Attaques esquivées ou parées, pouvoirs résistés et Bulles Anti-Magie', devise: 'Touché ? Jamais.' },
  { cle: 'protege', nom: 'Protecteur', pluriel: 'Protecteurs', icone: 'scream', unite: 'actions', quoi: 'Interpositions, insultes efficaces et hurlements effrayants', devise: 'Personne ne tape ses copains.' },
  { cle: 'soin', nom: 'Soigneur', pluriel: 'Soigneurs', icone: 'heart', unite: 'PV', quoi: 'PV rendus aux autres par Sacrifice, potions et parchemins (2 PV par D3)', devise: 'Sans lui, l\'équipe serait au cimetière.' },
  { cle: 'envoute', nom: 'Envoûteur', pluriel: 'Envoûteurs', icone: 'hypnosis', unite: 'malus', quoi: 'Sortilèges et compétences qui affaiblissent la cible', devise: 'Quand il passe, le monstre ne fait plus peur.' },
  { cle: 'eclaire', nom: 'Éclaireur', pluriel: 'Éclaireurs', icone: 'telescope', unite: 'repérages', quoi: 'CdM, Analyses Anatomiques, Vision lointaine et Vision Accrue', devise: 'Il sait déjà ce qui vous attend.' },
  { cle: 'ombre', nom: 'Ombre', pluriel: 'Ombres', icone: 'invisible-man', unite: 'actions', quoi: 'Camouflage, Invisibilité, Retraite et Voir le Caché', devise: 'Vous ne l\'avez pas vu. C\'est normal.' },
  { cle: 'trappe', nom: 'Trappeur', pluriel: 'Trappeurs', icone: 'trap', unite: 'actions', quoi: 'Pièges construits et pistages', devise: 'Regardez où vous mettez les pieds.' },
  { cle: 'voyage', nom: 'Voyageur', pluriel: 'Voyageurs', icone: 'deplacement-eclair', unite: 'bonds', quoi: 'Déplacements Éclair, téléportations et lévitations', devise: 'Déjà reparti.' },
  { cle: 'support', nom: 'Support', pluriel: 'Supports', icone: 'flask', unite: 'ouvrages', quoi: 'Potions et parchemins utilisés, lancers de potions, mélanges, painthures, réparations, bidouilles, grattages, concassages, écriture magique et champignons plantés', devise: 'Dans son sac, il y a toujours ce qu\'il faut.' },
  { cle: 'booste', nom: 'Survolté', pluriel: 'Survoltés', icone: 'augmentation-degats', unite: 'boosts', quoi: 'Augmentations des dégâts, de l\'attaque et de l\'esquive, Accélération du Métabolisme, Armure Éthérée, Régénération Accrue et Bulle Magique', devise: 'Attendez, il a encore une augmentation à lancer.' },
  { cle: 'pille', nom: 'Pilleur', pluriel: 'Pilleurs', icone: 'treasure', unite: 'trouvailles', quoi: 'Ramassages et identifications de trésors, identifications de champignons, télékinésie', devise: 'Ce qui traîne par terre est à lui.' },
]
export const styleDe = (cle) => STYLES.find((s) => s.cle === cle)

// Force d'un style, de 0 à 100 : place parmi ceux qui le pratiquent. v : [valeur, rang, pratiquants]
export const force = (v) => (v ? (100 * (v[2] - v[1] + 1)) / v[2] : 0)

// Styles pratiqués, du plus marqué au moins marqué ; à égalité, le plus rare (comme principaux() du serveur)
export const principaux = (profil) => STYLES.filter((s) => profil[s.cle]).sort((a, b) => {
  const [x, y] = [profil[a.cle], profil[b.cle]]
  return x[1] / x[2] - y[1] / y[2] || x[2] - y[2]
})
