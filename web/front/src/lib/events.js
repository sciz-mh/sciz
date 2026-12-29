import { capaciteFromFields } from './capacite'
// Types d'événements SCIZ (valeur de sciz_type côté serveur) et présentation associée.
import { image } from './images'
import { formatDateTime, wallMs } from './time'

export const EVENT_TYPES = [
  { key: 'combat', sciz: 'Combat', label: 'Combats', color: 'ev-combat' },
  { key: 'cdm', sciz: 'Connaissance des Monstres', label: 'CdM', color: 'ev-cdm' },
  { key: 'aa', sciz: 'Analyse Anatomique', label: 'AA', color: 'ev-aa' },
  { key: 'tresor', sciz: 'Trésor', label: 'Trésors', color: 'ev-tresor' },
  { key: 'champi', sciz: 'Champignon', label: 'Champignons', color: 'ev-champi' },
  { key: 'tp', sciz: 'Téléportation', label: 'Portails', color: 'ev-tp' },
  { key: 'cp', sciz: 'Construire un Piège', label: 'Pièges', color: 'ev-cp' },
  { key: 'suivant', sciz: 'Suivant', label: 'Suivants', color: 'ev-suivant' },
  { key: 'move', sciz: 'Déplacement', label: 'Déplacements', color: 'ev-move' },
  { key: 'user', sciz: 'Utilisateur', label: 'DLA & divers', color: 'ev-user' },
]
const BY_SCIZ = Object.fromEntries(EVENT_TYPES.map((t) => [t.sciz, t]))
const OTHER = { key: 'autre', sciz: null, label: 'Autres', color: 'ev-user' }

export const typeOf = (sciz) => BY_SCIZ[sciz] || OTHER

// Titre court : la notification coupée après le dernier numéro de trõll ou de monstre « (123456) »
export function shortTitle (line) {
  if (!line) return ''
  const ids = [...line.matchAll(/\(\d+\)/g)]
  if (!ids.length) return line
  const last = ids[ids.length - 1]
  return line.slice(0, last.index + last[0].length)
}

// Normalise un élément renvoyé par /api/events : { event, repr, icon }
export function normalizeEvent (item) {
  const e = item.event
  const time = wallMs(e.time)
  const repr = item.repr || ''
  const lines = repr.split('\n').map((l) => l.trimEnd())
  // La première ligne commence par l'horodatage "14/12/2026 10h16:10 " : on le retire pour l'affichage
  const first = (lines[0] || '').replace(/^\d{2}\/\d{2}\/\d{2,4} \d{2}h\d{2}:\d{2}\s*/, '')
  const type = typeOf(e.sciz_type)
  return {
    id: e.id,
    time,
    event: e,
    type,
    icon: image(item.icon),
    repr,
    summary: first || e.mail_subject || e.sciz_type || 'Événement',
    title: shortTitle(first) || e.mail_subject || e.sciz_type || 'Événement',
    extraLines: lines.slice(1).filter((l) => l.trim() !== ''),
    search: (repr + ' ' + (e.owner_nom || '')).toLowerCase(),
  }
}

// ----- Détails structurés par type -----
const isNum = (v) => v !== null && v !== undefined && v !== ''
export function range (min, max, suffix = '') {
  if (isNum(min) && isNum(max)) return min === max ? `${max}${suffix}` : `${min} à ${max}${suffix}`
  if (isNum(max)) return `< ${max}${suffix}`
  if (isNum(min)) return `> ${min}${suffix}`
  return null
}
const yesNo = (b) => (b === null || b === undefined ? null : b ? 'Oui' : 'Non')
const pos = (x, y, n) => (isNum(x) && isNum(y) && isNum(n) ? `X ${x} | Y ${y} | N ${n}` : null)
const pct = (v) => (isNum(v) ? `${v} %` : null)
// Dates de l'API (« Mon, 14 Dec 2026 20:08:00 GMT », heure de Paris) affichées en français
const API_DATE = /^[A-Z][a-z]{2}, \d{2} [A-Z][a-z]{2} \d{4} \d{2}:\d{2}:\d{2} GMT$/
const val = (v) => (!isNum(v) ? null : typeof v === 'string' && API_DATE.test(v) ? formatDateTime(wallMs(v)) : String(v))

// Chaque spec renvoie { title, subtitle, stats: [{label, value}], facts: [{label, value}] }
const SPECS = {
  cdm: (e) => ({
    title: `${e.mob_nom || 'Monstre'}${e.mob_age ? ' [' + e.mob_age + ']' : ''}`,
    subtitle: [e.mob_id && `n° ${e.mob_id}`, e.mob_race, isNum(e.blessure) && `blessé à ${e.blessure} %`].filter(Boolean).join(' | '),
    link: e.mob_link,
    avatar: e.mob_blason_uri,
    stats: [
      ['Niveau', range(e.niv_min, e.niv_max)],
      ['PV', range(e.pdv_min, e.pdv_max)],
      ['ATT', range(e.att_min, e.att_max, ' D6')],
      ['ESQ', range(e.esq_min, e.esq_max, ' D6')],
      ['DEG', range(e.deg_min, e.deg_max, ' D3')],
      ['REG', range(e.reg_min, e.reg_max, ' D3')],
      ['ARM', range(e.arm_min, e.arm_max, ' D3')],
      ['ARM phys.', range(e.arm_phy_min, e.arm_phy_max)],
      ['ARM mag.', range(e.arm_mag_min, e.arm_mag_max)],
      ['Vue', range(e.vue_min, e.vue_max, ' cases')],
      ['MM', range(e.mm_min, e.mm_max)],
      ['RM', range(e.rm_min, e.rm_max)],
    ],
    facts: [
      ['Attaques / tour', val(e.nb_att_tour)],
      ['Vitesse', val(e.vit_dep)],
      ['Durée du tour', range(e.tour_min, e.tour_max, ' h')],
      ['Vole', yesNo(e.vole)],
      ['Voit le caché', yesNo(e.vlc)],
      ['Attaque à distance', yesNo(e.att_dist)],
      ['Attaque magique', yesNo(e.att_mag)],
      ['DLA', val(e.dla)],
      ['Sang-froid', val(e.sang_froid)],
      ['Chargement', val(e.chargement)],
      ['Capacité spéciale', capaciteFromFields(e.capa_desc, e.capa_effet, e.capa_tour, e.capa_portee)],
      ['Bonus / malus', val(e.bonus_malus)],
    ],
  }),
  aa: (e) => ({
    title: `${e.troll_nom || 'Trõll'}${e.troll_id ? ' (' + e.troll_id + ')' : ''}`,
    subtitle: [e.troll_race, isNum(e.niv) && `niveau ${e.niv}`, isNum(e.blessure) && `blessé à ${e.blessure} %`].filter(Boolean).join(' | '),
    link: e.troll_link,
    avatar: e.troll_blason_uri,
    stats: [
      ['PV', range(e.base_pdv_min, e.base_pdv_max)],
      ['ATT', range(e.base_att_min, e.base_att_max, ' D6')],
      ['ESQ', range(e.base_esq_min, e.base_esq_max, ' D6')],
      ['DEG', range(e.base_deg_min, e.base_deg_max, ' D3')],
      ['REG', range(e.base_reg_min, e.base_reg_max, ' D3')],
      ['ARM', range(e.base_arm_min, e.base_arm_max)],
      ['Vue', range(e.base_vue_min, e.base_vue_max, ' cases')],
    ],
    facts: [],
  }),
  combat: (e) => ({
    title: [e.type, e.subtype].filter(Boolean).join(' | ') || 'Combat',
    subtitle: [e.att_nom && `${e.att_nom}${e.att_id ? ' (' + e.att_id + ')' : ''}`, e.def_nom && `→ ${e.def_nom}${e.def_id ? ' (' + e.def_id + ')' : ''}`].filter(Boolean).join(' '),
    stats: [
      ['Attaque', val(e.att)],
      ['Esquive', val(e.esq)],
      ['Parade', val(e.par)],
      ['Réflexe', val(e.ref)],
      ['Dégâts', val(e.deg)],
      ['Armure', val(e.arm)],
      ['PV perdus', val(e.pdv)],
      ['Soin', val(e.soin)],
      ['Vie restante', val(e.vie)],
      ['Blessure', pct(e.blessure)],
      ['Déstab.', val(e.destab)],
      ['Stab.', val(e.stab)],
      ['Résistance', val(e.resi)],
      ['Seuil (SR)', val(e.sr)],
    ],
    facts: [
      ['Autre cible', e.autre_nom ? `${e.autre_nom}${e.autre_id ? ' (' + e.autre_id + ')' : ''}` : null],
      ['Trésor', val(e.tresor_nom)],
      ['Capacité spéciale', capaciteFromFields(e.capa_desc, e.capa_effet, e.capa_tour, null)],
      ['Résisté', e.flag_resist ? 'Oui' : null],
      ['Massacre', e.massacre ? 'Oui' : null],
      ['Position', pos(e.pos_x, e.pos_y, e.pos_n)],
      ['Direction', [e.dir_for, e.dir_x, e.dir_y, e.dir_n].filter(isNum).join(' ') || null],
    ],
  }),
  tresor: (e) => ({
    title: e.tresor_nom || e.nom || 'Trésor',
    subtitle: [e.type, e.tresor_id && `n° ${e.tresor_id}`].filter(Boolean).join(' | '),
    link: e.tresor_link,
    stats: [],
    facts: [
      ['Type', val(e.tresor_type)],
      ['Templates', val(e.templates)],
      ['Mithril', e.mithril ? 'Oui' : null],
      ['Effet', val(e.effet)],
      ['Position', pos(e.pos_x, e.pos_y, e.pos_n)],
    ],
  }),
  champi: (e) => ({
    title: e.nom || 'Champignon',
    subtitle: [e.type, e.champi_id && `n° ${e.champi_id}`].filter(Boolean).join(' | '),
    stats: [],
    facts: [
      ['Qualité', val(e.qualite)],
      ['Position', pos(e.pos_x, e.pos_y, e.pos_n)],
    ],
  }),
  tp: (e) => ({
    title: `Portail${e.portail_id ? ' n° ' + e.portail_id : ''}`,
    subtitle: '',
    stats: [],
    facts: [
      ['Départ', pos(e.pos_x, e.pos_y, e.pos_n)],
      ['Destination', pos(e.pos_x_dst, e.pos_y_dst, e.pos_n_dst)],
      ['Dispersion', pos(e.pos_x_disp, e.pos_y_disp, e.pos_n_disp)],
    ],
  }),
  move: (e) => ({
    title: (e.type || 'Déplacement') + (e.portail_id ? ` (${e.portail_id})` : ''),
    subtitle: '',
    stats: [],
    facts: [
      ['Départ', pos(e.src_x, e.src_y, e.src_n)],
      ['Arrivée', pos(e.pos_x, e.pos_y, e.pos_n)],
      ['Désorientation', e.capa_effet ? e.capa_effet.split('.')[0] + (isNum(e.capa_tour) ? ` (${e.capa_tour} tour${e.capa_tour > 1 ? 's' : ''})` : '') : null],
    ],
  }),
  cp: (e) => ({
    title: e.piege_type ? `Piège ${e.piege_type}` : 'Piège',
    subtitle: e.piege_id ? `n° ${e.piege_id}` : '',
    stats: [
      ['MM', val(e.piege_mm)],
      ['Dégâts', range(e.deg_min, e.deg_max)],
    ],
    facts: [['Position', pos(e.pos_x, e.pos_y, e.pos_n)]],
  }),
  suivant: (e) => ({
    title: e.follower_nom || 'Suivant',
    subtitle: [e.type, e.follower_id && `n° ${e.follower_id}`].filter(Boolean).join(' | '),
    stats: [],
    facts: [
      ['Description', val(e.desc)],
      ['Position', pos(e.pos_x, e.pos_y, e.pos_n)],
    ],
  }),
  user: (e) => ({
    title: e.type || 'Événement',
    subtitle: '',
    stats: [
      ['PA', val(e.pa)],
      ['PV', isNum(e.pdv) ? (isNum(e.pv_max) ? `${e.pdv} / ${e.pv_max}` : String(e.pdv)) : null],
      ['Concentration', isNum(e.concentration) ? `${e.concentration} %` : null],
    ],
    facts: [
      ['Prochaine DLA', val(e.next_dla)],
      ['Précédente DLA', val(e.old_dla)],
      ['Description', val(e.desc)],
      ['Position', pos(e.pos_x, e.pos_y, e.pos_n)],
    ],
  }),
}

export function eventDetails (item) {
  const spec = SPECS[item.type.key]
  if (!spec) return null
  const d = spec(item.event)
  const clean = (arr) => arr.map(([label, value]) => ({ label, value })).filter((x) => x.value !== null && x.value !== undefined && x.value !== '')
  const gains = [
    ['PX', item.event.px], ['RM', item.event.rm], ['MM', item.event.mm], ['Fatigue', item.event.fatigue],
  ].filter(([, v]) => isNum(v) && v !== 0).map(([label, v]) => ({ label, value: `+${v}` }))
  if (item.type.key !== 'user' && isNum(item.event.pa)) gains.push({ label: 'PA', value: item.event.pa ? `-${item.event.pa}` : '0', cout: true })   // les PA d'une DLA sont ceux qui restent
  const extra = [['État', item.event.etat], ['Objets utilisés', item.event.objets]]
  return { ...d, title: d.title.replaceAll('´', '’'), stats: clean(d.stats), facts: clean([...d.facts, ...extra.filter(([l]) => ![...d.facts, ...d.stats].some(([x]) => x === l))]), gains }
}
