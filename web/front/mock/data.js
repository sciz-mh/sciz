// Données de démonstration INVENTÉES pour le développement (aucune donnée réelle de joueur).
// Capacités spéciales, telles que stockées par SCIZ (effets séparés par |, espaces finaux compris)
const CAPAS = [
  { capa_desc: 'Venin', capa_effet: 'PV  ', capa_tour: 2, capa_portee: 'Automatique' },
  { capa_desc: 'Spores', capa_effet: 'Esquive | Dégâts | Régénération | Vue  ', capa_tour: 2, capa_portee: 'De zone' },
  { capa_desc: 'Aura de Feu', capa_effet: 'PV ', capa_tour: null, capa_portee: 'De zone' },
  { capa_desc: 'Absorption de Pouvoir', capa_effet: 'MM | RM  ', capa_tour: 2, capa_portee: null },
  { capa_desc: 'Maladie', capa_effet: 'Dégâts | Régénération  ', capa_tour: 6, capa_portee: 'Au toucher' },
]


// Générateur pseudo-aléatoire déterministe
let seed = 42
const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648)
const pick = (a) => a[Math.floor(rnd() * a.length)]
const int = (a, b) => a + Math.floor(rnd() * (b - a + 1))

// Heure murale de Paris -> chaîne au format Flask ("Mon, 14 Dec 2026 10:16:10 GMT")
const parts = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Paris', hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' })
export function parisWall (epoch = Date.now()) {
  const p = Object.fromEntries(parts.formatToParts(new Date(epoch)).map((x) => [x.type, x.value]))
  return Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute, +p.second)
}
export const httpDate = (wall) => new Date(wall).toUTCString()
const pad = (n) => String(n).padStart(2, '0')
const reprStamp = (wall) => {
  const d = new Date(wall)
  return `${pad(d.getUTCDate())}/${pad(d.getUTCMonth() + 1)}/${d.getUTCFullYear()} ${pad(d.getUTCHours())}h${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())}`
}

export const ME = { id: 104001, nom: 'Grümf le Vaillant', blason_uri: null }
export const TROLLS = [
  ME,
  { id: 104002, nom: 'Bérénice des Ombres', blason_uri: null },
  { id: 104003, nom: 'Krok Mâchefer', blason_uri: null },
  { id: 104004, nom: 'Ysolde la Rousse', blason_uri: null },
  { id: 104005, nom: 'Old Bàrnabé', blason_uri: null },
  { id: 104006, nom: 'Pïf Paf', blason_uri: null },
]
export const MAISONNEE = [{ id: 104010, nom: 'Petit Grümf', blason_uri: null }]
export const OTHERS = [
  { id: 104020, nom: 'Zorglùb', blason_uri: null },
  { id: 104021, nom: 'Mère Michèle', blason_uri: null },
  { id: 104022, nom: 'Trõlliwood', blason_uri: null },
  { id: 104023, nom: 'Gnark', blason_uri: null },
]
const troll = (id) => [...TROLLS, ...MAISONNEE, ...OTHERS].find((t) => t.id === id)

const hooksFor = (cid, withJwt = true) => ['Discord', 'Miaou', 'Mountyzilla', 'Hangouts'].map((type, i) => ({
  id: cid * 10 + i, coterie_id: cid, type,
  jwt: withJwt && type !== 'Hangouts' ? `eyJmb2NrIjoibW9jayJ9.${type.toLowerCase()}${cid}.signature` : null,
  last_event_id: 0, format: null, channel_id: type === 'Discord' && cid === 2 ? '1180000000000000001' : null,
}))

export const db = {
  coteries: [
    { id: 1, nom: 'Coterie de Grümf le Vaillant', desc: null, blason_uri: null, grouped: false },
    { id: 2, nom: 'Les Chasseurs du Nord', desc: 'Groupe de chasse des plaines glacées', blason_uri: null, grouped: true },
    { id: 3, nom: 'Confrérie du Champignon', desc: 'Cueillette et dégustation', blason_uri: null, grouped: true },
    { id: 4, nom: 'La Horde Joyeuse', desc: 'On vous attend !', blason_uri: null, grouped: true },
  ],
  // partages : user_id -> { admin, pending, sharing... }
  partages: {
    1: [{ user_id: ME.id, admin: true }],
    2: [
      { user_id: ME.id, admin: true }, { user_id: 104002, admin: true },
      { user_id: 104003 }, { user_id: 104004 }, { user_id: 104005, sharingView: false },
      { user_id: 104021, pending: true },
    ],
    3: [{ user_id: 104006, admin: true }, { user_id: ME.id }, { user_id: 104004 }],
    4: [{ user_id: 104022, admin: true }, { user_id: ME.id, pending: true }],
  },
  hooks: { 1: hooksFor(1), 2: hooksFor(2), 3: hooksFor(3), 4: hooksFor(4, false) },
  profil: { sciz_mail: '104001.k3x9q2ab@sciz.fr', user_mail: 'grumf@example.org', session: 8, pwd_mh: '', max_sp_dyn: 4, max_sp_sta: 2, count_sp_dyn: 3, count_sp_sta: 0 },
  events: [],
}

let pid = 1
for (const [cid, list] of Object.entries(db.partages)) {
  for (const p of list) {
    Object.assign(p, {
      id: pid++, coterie_id: +cid, start: httpDate(parisWall() - 86400000 * 30), end: null,
      admin: !!p.admin, pending: !!p.pending,
      sharingEvents: p.sharingEvents ?? true, sharingProfile: p.sharingProfile ?? true, sharingView: p.sharingView ?? true, sharingInventaire: p.sharingInventaire ?? true, sharingInventaireGuilde: p.sharingInventaireGuilde ?? false,
      hookPropagation: p.hookPropagation ?? true,
    })
  }
}

export const activeMembers = (cid) => db.partages[cid].filter((p) => !p.pending && !p.end).map((p) => p.user_id)

// ----- Événements -----
const MOBS = [
  ['Gobelin Magique', 'Jeune', 'Humanoïde'], ['Squelette', 'Ancien', 'Mort-vivant'], ['Ombre de Roches', 'Adulte', 'Élémentaire'],
  ['Crasc Médius', 'Vénérable', 'Insecte'], ['Nécrophage', 'Naissant', 'Mort-vivant'], ['Loup-Garou', 'Mature', 'Monstre'],
  ['Gowap Sauvage', 'Adulte', 'Animal'], ['Feu Follet', 'Jeune', 'Élémentaire'],
]
const TRESORS = ['Potion de Rhubarbe', 'Épée Courte', 'Casque à cornes', 'Anneau de Protection', 'Parchemin Étrange', 'Gigots de Gob', 'Cuir Bouilli']
const CHAMPIS = ['Bolet Péteur', 'Phytomassus Xilénique', 'Pied Jaune', 'Truffe Sombre', 'Girolle des Mines']
const QUALITES = ['Salé', 'Frais', 'Bon', 'Excellent']
const BATTLE_ICONS = ['shield.svg', 'shield.svg', 'mace.svg', 'fencing.svg', 'skull.svg', 'fireball.svg', 'explosion.svg']

function baseEvent (id, owner, wall, sciz_type) {
  const subject = `[MH] ${sciz_type}`
  return {
    id, owner_id: owner.id, owner_nom: owner.nom, owner_blason_uri: owner.blason_uri, owner_link: null,
    time: httpDate(wall), mh_type: null, sciz_type,
    mail_subject: subject,
    mail_body: `Bonjour ${owner.nom},\n\nVoici le détail de votre action du ${reprStamp(wall)}.\n\n(Mail d'exemple généré pour la démonstration.)\n\n-- \nMountyHall`,
    rm: null, mm: null, px: rnd() < 0.5 ? int(1, 4) : null, fatigue: null,
  }
}
const cid = () => `${int(1, 9)}${int(100000, 999999)}`
const posStr = (x, y, n) => `X = ${x} | Y = ${y} | N = ${n}`

function makeEvent (id, owner, wall) {
  const r = rnd()
  const stamp = reprStamp(wall)
  const ownerStr = `${owner.nom} (${owner.id})`
  if (r < 0.32) {
    const [nom, age] = pick(MOBS)
    const mobId = cid()
    const att = int(5, 40), esq = int(5, 40)
    const touched = att > esq
    const def = rnd() < 0.5
    const e = { ...baseEvent(id, owner, wall, 'Combat'), type: pick(['Attaque', 'Frappe Furtive', 'Projectile Magique', 'Coup de Butoir']), subtype: touched ? (rnd() < 0.15 ? 'critique' : '') : 'esquivé(e)' }
    Object.assign(e, def
      ? { att_id: +mobId, att_nom: `${nom} [${age}]`, def_id: owner.id, def_nom: owner.nom }
      : { att_id: owner.id, att_nom: owner.nom, def_id: +mobId, def_nom: `${nom} [${age}]` })
    Object.assign(e, { att, esq, deg: touched ? int(4, 30) : null, pdv: touched ? int(1, 25) : null, vie: touched ? int(-5, 80) : null, blessure: touched ? int(5, 95) : null })
    const mort = e.vie !== null && e.vie <= 0
    const text = `${stamp} ${mort ? 'MORT ' : ''}${e.type}${e.subtype ? ' ' + e.subtype : ''} de ${e.att_nom} (${e.att_id}) sur ${e.def_nom} (${e.def_id})${touched ? ` : ${e.pdv} PV` : ''} (att ${att} esq ${esq}${e.px ? ' px +' + e.px : ''})`
    return { event: e, repr: text, icon: mort ? 'skull.svg' : pick(BATTLE_ICONS) }
  }
  if (r < 0.46) {
    const [nom, age, race] = pick(MOBS)
    const mobId = cid()
    const n = int(1, 20)
    const e = { ...baseEvent(id, owner, wall, 'Connaissance des Monstres'), mob_id: +mobId, mob_nom: nom, mob_age: age, mob_race: race, mob_tag: null, mob_blason_uri: null, mob_link: null,
      cdm_niv: int(1, 4), blessure: pick([0, 0, 20, 40, 75]), niv_min: n, niv_max: n + 2, pdv_min: n * 10, pdv_max: n * 10 + 30,
      att_min: Math.ceil(n / 2), att_max: Math.ceil(n / 2) + 2, esq_min: Math.ceil(n / 2), esq_max: Math.ceil(n / 2) + 2,
      deg_min: n, deg_max: n + 2, reg_min: 1, reg_max: 3, arm_min: 1, arm_max: 3, arm_phy_min: n, arm_phy_max: n + 2, arm_mag_min: null, arm_mag_max: null,
      vue_min: 2, vue_max: 4, mm_min: 200, mm_max: 500, rm_min: 100, rm_max: 400, nb_att_tour: 1, vit_dep: pick(['Lente', 'Normale', 'Rapide']),
      vlc: rnd() < 0.2, vole: rnd() < 0.2, att_dist: rnd() < 0.3, att_mag: rnd() < 0.3, dla: null, sang_froid: null, tour_min: 12, tour_max: 14,
      chargement: null, bonus_malus: null, ...(rnd() < 0.45 ? pick(CAPAS) : { capa_desc: null, capa_effet: null, capa_tour: null, capa_portee: null }) }
    const text = `${stamp} Connaissance des monstres (${e.cdm_niv}) de ${ownerStr} sur ${nom} [${age}] (${mobId}) : ${e.blessure}% \n${race} \nNiv ${e.niv_min}-${e.niv_max}\nPV ${e.pdv_min}-${e.pdv_max}\nATT ${e.att_min}-${e.att_max}D6\nESQ ${e.esq_min}-${e.esq_max}D6\nDEG ${e.deg_min}-${e.deg_max}D3\nREG ${e.reg_min}-${e.reg_max}D3\nARM ${e.arm_min}-${e.arm_max}D3\nVUE 2-4 cases\nMM 200-500\nRM 100-400\nTour : 12-14h\nVitesse : ${e.vit_dep} `
    return { event: e, repr: text, icon: 'monster-map-icon.svg' }
  }
  if (r < 0.54) {
    const target = pick(OTHERS)
    const niv = int(5, 60)
    const e = { ...baseEvent(id, owner, wall, 'Analyse Anatomique'), troll_id: target.id, troll_nom: target.nom, troll_blason_uri: null, troll_link: null, niv, blessure: 0,
      base_pdv_min: 70, base_pdv_max: 100, base_att_min: 3, base_att_max: 5, base_esq_min: 6, base_esq_max: 8, base_deg_min: 6, base_deg_max: 8, base_reg_min: 3, base_reg_max: 5, base_arm_min: null, base_arm_max: 3, base_vue_min: 3, base_vue_max: 5 }
    return { event: e, repr: `${stamp} Analyse anatomique de ${ownerStr} sur ${target.nom} (${target.id}) : 0% \nNiv ${niv}\nPV 70-100\nATT 3-5D6\nESQ 6-8D6\nDEG 6-8D3\nREG 3-5D3\nARM <3\nVUE 3-5 cases${e.px ? ' (px +' + e.px + ')' : ''}`, icon: 'troll-map-icon.svg' }
  }
  if (r < 0.66) {
    const nom = pick(TRESORS)
    const tid = cid()
    const action = pick(['Identification des Trésors', 'Ramassage', 'Télékinésie (ramassage)', 'Dépôt'])
    const e = { ...baseEvent(id, owner, wall, 'Trésor'), type: action, tresor_id: +tid, nom, tresor_nom: nom, tresor_type: 'Équipement', templates: null, mithril: false, effet: rnd() < 0.4 ? 'ATT +1 | DEG +2' : null, tresor_link: null, pos_x: int(-80, 80), pos_y: int(-80, 80), pos_n: int(-90, -1) }
    return { event: e, repr: `${stamp} ${action} de ${ownerStr} : ${nom} (${tid})${e.effet ? ' (' + e.effet + ')' : ''}${e.px ? ' (px +' + e.px + ')' : ''}`, icon: 'treasure-map-icon.svg' }
  }
  if (r < 0.74) {
    const nom = `${pick(CHAMPIS)} ${pick(QUALITES)}`
    const chid = cid()
    const e = { ...baseEvent(id, owner, wall, 'Champignon'), type: 'Identification des Champignons', champi_id: +chid, nom, qualite: null, pos_x: int(-80, 80), pos_y: int(-80, 80), pos_n: int(-90, -1) }
    return { event: e, repr: `${stamp} Identification des Champignons de ${ownerStr} : ${nom} (${chid}) en ${posStr(e.pos_x, e.pos_y, e.pos_n)}${e.px ? ' (px +' + e.px + ')' : ''}`, icon: 'mushroom-map-icon.svg' }
  }
  if (r < 0.79) {
    const e = { ...baseEvent(id, owner, wall, 'Téléportation'), portail_id: int(4400000, 4499999), pos_x: int(-80, 80), pos_y: int(-80, 80), pos_n: int(-90, -1), pos_x_dst: int(-80, 80), pos_y_dst: int(-80, 80), pos_n_dst: int(-90, -1), pos_x_disp: int(-10, 10), pos_y_disp: int(-10, 10), pos_n_disp: int(-4, 0) }
    return { event: e, repr: `${stamp} Portail de téléportation (${e.portail_id}) de ${ownerStr} en ${posStr(e.pos_x, e.pos_y, e.pos_n)} vers ${posStr(e.pos_x_dst, e.pos_y_dst, e.pos_n_dst)}${e.px ? ' (px +' + e.px + ')' : ''}`, icon: 'portal.png' }
  }
  if (r < 0.83) {
    const e = { ...baseEvent(id, owner, wall, 'Construire un Piège'), piege_id: int(100000, 999999), piege_type: pick(['à Feu', 'de Glu']), piege_mm: int(100, 900), deg_min: 2, deg_max: 12, pos_x: int(-80, 80), pos_y: int(-80, 80), pos_n: int(-90, -1) }
    return { event: e, repr: `${stamp} Construire un Piège ${e.piege_type} (${e.piege_id}) de ${ownerStr} en ${posStr(e.pos_x, e.pos_y, e.pos_n)} (MM ${e.piege_mm})`, icon: 'trap.png' }
  }
  if (r < 0.9) {
    const e = { ...baseEvent(id, owner, wall, 'Suivant'), type: 'Arrivée', follower_id: int(7500000, 7699999), follower_nom: 'Gowap Apprivoisé [Ancêtre]', desc: null, pos_x: int(-80, 80), pos_y: int(-80, 80), pos_n: int(-90, -1) }
    return { event: e, repr: `${stamp} Arrivée de ${e.follower_nom} (${e.follower_id}) appartenant à ${ownerStr} en ${posStr(e.pos_x, e.pos_y, e.pos_n)}`, icon: 'follower-map-icon.svg' }
  }
  const late = rnd() < 0.5
  const e = { ...baseEvent(id, owner, wall, 'Utilisateur'), type: late ? 'DLA reportée' : 'DLA dépassée', pa: late ? 4 : null, pdv: late ? 170 : null, pv_max: late ? 170 : null, concentration: null, next_dla: late ? '10h55' : null, old_dla: null, desc: null, pos_x: late ? -75 : null, pos_y: late ? -62 : null, pos_n: late ? -55 : null }
  return { event: e, repr: late ? `${stamp} DLA reportée pour ${ownerStr} : prochaine DLA à 10h55 (4 PA 170/170 PV fatigue 0 X = -75 Y = -62 N = -55)` : `${stamp} DLA dépassée pour ${ownerStr}`, icon: 'troll-map-icon.svg' }
}

// ~420 événements sur 6 jours pour les membres des coteries
const owners = [...new Set(Object.keys(db.partages).flatMap((c) => activeMembers(c)))].map(troll)
let eid = 900000
let t = parisWall() - 5 * 60 * 1000
for (let i = 0; i < 420; i++) {
  t -= int(2, 40) * 60 * 1000
  db.events.push(makeEvent(eid--, pick(owners), t))
}

// Un événement « frais » toutes les ~2 min pour tester le rafraîchissement automatique
export function maybeNewEvent () {
  const last = db.events.reduce((m, e) => Math.max(m, Date.parse(e.event.time)), 0)
  const now = parisWall()
  if (now - last > 120000) {
    const maxId = db.events.reduce((m, e) => Math.max(m, e.event.id), 0)
    db.events.push(makeEvent(maxId + 1, pick(owners), now))
  }
}

export const MOB_LIST = MOBS.map(([n, a]) => ({ nom: `${n} [${a}]`, blason_uri: null }))
export function bestiaire (name, age) {
  // Même forme que sg.req.bestiaire() : une chaîne multiligne
  return `${name} [${age}] \nNiveau 3-5\nPdV : 40-60\nAttaque : 3-5D6\nEsquive : 2-4D6\nDégâts : 4-6D3\nRégénération : 1-2D3\nArmure Physique : 2-4\nArmure Magique : <2\nVue : 3-5 cases\nMaitrise Magique : 200-500\nRésistance Magique : 300-600\nCapacité spéciale : Spores ; Esquive | Dégâts | Régénération | Vue ; 2T ; De zone\nNombre d'attaque par tour : 1\nVitesse : Normale\nVoit le caché : Non\nAttaque à distance : Oui\nAttaque magique : Non\nBasé sur 17 CDM de 9 monstres`
}

export const CALLS = Array.from({ length: 23 }, (_, i) => ({
  user_id: ME.id, nom: i % 3 ? 'Profil4' : 'Vue2', type: 'Dynamique',
  time: httpDate(parisWall() - i * 3.7 * 3600000), status: i === 4 ? 3 : i === 9 ? 4 : 0, manual: i % 4 === 0, ...(i === 1 ? { manual: true, par_id: 104003, par_nom: 'Krok Mâchefer' } : {}),
}))

// État de départ, pour rejouer les parcours de bout en bout sur des données neuves (POST /api/mock/reset)
const INITIAL = structuredClone(db)
export function resetDb () {
  for (const k of Object.keys(INITIAL)) db[k] = structuredClone(INITIAL[k])
}

export { troll }
