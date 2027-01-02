// Fausse API SCIZ pour le développement : `npm run dev:mock`.
// Reproduit les routes et les formats de web/server.py avec les données inventées de mock/data.js.
import { db, ME, TROLLS, MAISONNEE, OTHERS, troll, activeMembers, MOB_LIST, bestiaire, CALLS, httpDate, parisWall, maybeNewEvent, resetDb } from './data.js'
import STATS from './stats.json' with { type: 'json' }

const b64url = (o) => Buffer.from(JSON.stringify(o)).toString('base64url')
function fakeJwt (t) {
  const now = Math.floor(Date.now() / 1000)
  return [b64url({ alg: 'HS256', typ: 'JWT' }), b64url({ identity: t.id, nom: t.nom, blason_uri: t.blason_uri, hook_type: 'USER', iat: now, exp: now + db.profil.session * 3600 }), 'mock-signature'].join('.')
}
let currentUser = ME

// Échos : mêmes règles que modules/echos.py, en plus simple
const ECHOS = {
  echos: [
    { id: 1, titre: 'Rassemblement', texte: '<b>Rassemblement</b> au Nid du 5<ul><li>Potions de soin</li><li>Pas de baroufle</li></ul>', general: true, public: true, trolls: [], groupes: [], expiration: null, creation: '2026-12-27T21:10', lus: [] },
    { id: 2, titre: 'Garder des PA', texte: 'Gardez 4 PA pour le Mohrg.', general: false, public: false, trolls: [104001], groupes: [1], expiration: '2027-01-03T20:00', creation: '2026-12-28T09:00', lus: [104001] },
    { id: 3, titre: 'Ancien plan', texte: 'Ancien plan.', general: true, public: true, trolls: [], groupes: [], expiration: '2026-12-01T00:00', creation: '2026-11-20T09:00', lus: [] },
  ],
  groupes: [{ id: 1, nom: 'Tanks', trolls: [] }],
}
function echosOut (cid) {
  const m = activeMembers(cid).map((id, i) => ({ id, nom: troll(id).nom, race: ['Skrim', 'Kastar', 'Durakuir'][i % 3], niv: 20 + i * 10, guilde: i % 2 ? 'Les Essais' : null }))
  if (!ECHOS.groupes[0].trolls.length) ECHOS.groupes[0].trolls = m.slice(0, 2).map((t) => t.id)
  const admin = !!myPartage(cid).admin
  return { coterie: { id: Number(cid), nom: 'Coterie' }, admin, membres: admin ? m : [], groupes: admin ? ECHOS.groupes : [], echos: ECHOS.echos.map((e) => {
    const vises = m.filter((t) => e.general || e.trolls.includes(t.id) || ECHOS.groupes.some((g) => e.groupes.includes(g.id) && g.trolls.includes(t.id)))
    return { ...e, auteur: ME.nom, expire: !!e.expiration && e.expiration < new Date().toISOString(), pour: vises.map((t) => ({ ...t, lu: e.lus.includes(t.id) })), moi: vises.some((t) => t.id === currentUser.id), lu: e.lus.includes(currentUser.id), noms_groupes: ECHOS.groupes.filter((g) => e.groupes.includes(g.id)).map((g) => g.nom) }
  }).filter((e) => admin || (!e.expire && (e.public || e.moi))) }
}

// Carte : monstres répartis au hasard, toujours les mêmes
const CARTE = (() => {
  let g = 7
  const r = (a, b) => { g = (g * 16807) % 2147483647; return a + (g % (b - a + 1)) }
  const pt = () => ({ x: r(-100, 100), y: r(-100, 100), n: r(-100, -1), vu: [r(1, 500), r(1500, 9000), r(11000, 40000)][r(0, 2)] })
  const noms = [['Daemonite', 'Démon', 26], ['Gobelin', 'Humanoide', 4], ['Capitan', 'Mort-Vivant', 35], ['Pititabeille', 'Insecte', 1]]
  const suite = (nb, f) => Array.from({ length: nb }, (_, i) => f(i))
  return {
    coterie: {
      diplomatie: [{ id: 1, genre: 'guilde', cible: '77', nom: 'Les Essais', statut: 'ennemi', note: 'Attaquent en groupe', auteur: 'Grümf le Vaillant' }, { id: 2, genre: 'espece', cible: 'Daemonite', nom: 'Daemonite', statut: 'surveille', note: null, auteur: null }, { id: 3, genre: 'troll', cible: '104001', nom: 'Grümf le Vaillant', statut: 'ami', note: null, auteur: null }], admin: true, heure: '2026-12-17T11:30:00', jours: 7, partagent: 6, moi: { x: 12, y: -8, n: -30 },
      trolls: [{ id: 104001, nom: 'Grümf le Vaillant', race: 'Durakuir', niv: 42, guilde: 'Les Essais', guilde_id: 77, membre: true, x: 12, y: -8, n: -30, vu: 5 }, { id: 104999, nom: 'Ombre', race: 'Skrim', niv: 38, guilde: null, guilde_id: null, membre: false, x: 10, y: -9, n: -30, vu: 45, fantome: true }, ...suite(120, (i) => ({ id: 105000 + i, nom: 'Trõll ' + i, race: 'Skrim', niv: r(1, 60), guilde: i % 3 ? null : 'Les Essais', guilde_id: i % 3 ? null : 77, membre: i < 6, ...pt() }))],
      monstres: [{ id: 8000001, nom: 'Daemonite', age: 'Novice', tag: null, niv: [26, 28], famille: 'Démon', suivant: false, x: 12, y: -8, n: -31, vu: 5 }, { id: 8000002, nom: 'Mohrg', age: 'Antique', tag: null, niv: [40, 42], famille: 'Mort-Vivant', suivant: false, x: 14, y: -8, n: -31, vu: 130, fantome: true }, { id: 8000003, nom: 'Daemonite', age: 'Doyen', tag: null, niv: [30, 32], famille: 'Démon', suivant: false, x: 12, y: -8, n: -32, vu: 200, fantome: true, par: 64130 }, ...suite(3000, (i) => { const m = noms[r(0, 3)]; return { id: 8100000 + i, nom: i % 9 ? m[0] : 'Gowap Apprivoisé', age: 'Novice', tag: null, niv: i % 11 ? [m[2], m[2] + 2] : null, famille: m[1], suivant: i % 9 === 0, ...pt() } })],
      tresors: suite(900, (i) => ({ id: 17000000 + i, nom: 'Potion', type: 'Potion', ...pt() })), champignons: suite(200, (i) => ({ id: 9000000 + i, nom: 'Champignon', ...pt() })),
      noms: { 64130: 'Guldur' },
      liens: [[12, -8, -10, 20, 5, -40, 1]],
      pieges: [{ id: 4000001, nom: 'Piège à Feu', x: 13, y: -8, n: -30, coterie: true }, { id: 4000002, nom: 'Piège à Glue', x: 16, y: -10, n: -30, coterie: false }],
    },
    lieux: { noms: ['Puits', 'Grande Tanière (9)', 'Forge', 'Nid', 'Portail de Téléportation'], genres: ['danger', 'lieu', 'lieu', 'repaire', 'transport'], lieux: suite(1500, (i) => { const k = r(0, 4); return [4100000 + i, k, k, r(-100, 100), r(-100, 100), r(-100, -1)] }), trous: suite(306, () => [r(-100, 100), r(-100, 100), [-99, -69, -59][r(0, 2)]]) },
    stations: suite(350, (i) => [1900000 + i, r(-100, 100), r(-100, 100), r(-95, -10), [0, 0, 100, 1000, 99999][r(0, 4)], [0.6, 1, 1.4][r(0, 2)], 'Téléporteur ' + i]),
  }
})()

// Styles de jeu : valeurs d'essai
const CAPAS = { envoute: ['Rafale Psychique', 'Hypnotisme', 'Glue'], eclaire: ['Connaissance des Monstres', 'Pistage'], ombre: ['Camouflage', 'Invisibilité'], voyage: ['Déplacement Eclair', 'Téléportation'], trappe: ['Pistage'], support: ['Lancer de Potions', 'Mélange Magique'], booste: ['Armure Ethérée', 'Bulle Magique'], esquive: ['Bulle Anti-Magie'], pille: ['Identification des Trésors', 'Télékinésie'], protege: ['Hurlement Effrayant'] }
const CLES = ['frappe', 'tank', 'esquive', 'protege', 'soin', 'envoute', 'eclaire', 'ombre', 'trappe', 'voyage', 'support', 'booste', 'pille']
const STYLES_ESSAI = Object.fromEntries(CLES.map((k, i) => [k, { n: [744273, 80284, 30151, 1111, 15688, 3535, 5207, 928, 471, 14669, 1131, 3200, 3646][i], joueurs: [366, 371, 386, 207, 124, 268, 345, 181, 90, 364, 126, 210, 347][i], principal: [42, 42, 42, 16, 9, 44, 45, 38, 5, 60, 18, 30, 34][i],
  capas: (CAPAS[k] || []).map((nom, j) => ({ nom, n: 900 - 300 * j })) }]))
function coterieStats () {
  const noms = ['Guldur (64130)', 'Cageux (92255)', 'Sisyphe (113073)', 'Gandalf (3)', 'Slayer (9280)', 'mormorod (82165)', 'And You Will Know My Name Is The Trõll (112873)']
  const valeur = (i, k) => (k === 7 || (i * 7 + k * 5) % 6 === 0 ? 0 : ((i * 37 + k * 53) % 89) * (k < 2 ? 41 : k === 4 ? 9 : 1))
  const rangees = CLES.map((_, k) => noms.map((nom, i) => ({ nom, i, n: valeur(i, k) })).filter((x) => x.n).sort((a, b) => b.n - a.n))
  const simple = (k) => noms.slice(k % 4).map((nom, j) => ({ nom, n: 900 - 130 * j - 9 * k }))
  const classements = Object.fromEntries(['degats', 'tues', 'encaisse', 'danse', 'miracule', 'gaffe', 'interpos', 'insultes', 'def_esq', 'pouv_resi', 'parees', 'objets', 'capas', 'px', 'mm', 'rm', 'pv1', 'soigne', 'sacrifie', 'esq', 'arm', 'reg', 'deg', 'att', 'vue', 'flash', ...Object.values(CAPAS).flat().map((c) => 'capa:' + c)].map((k, i) => [k, simple(i)]))
  CLES.forEach((k, i) => { classements['style:' + k] = rangees[i].map(({ nom, n }) => ({ nom, n })) })
  return {
    periode: STATS.stats.periode, membres: noms.length, totaux: { def: 210, def_esq: 88, tues: 48, degats: 15230, subis: 8120, morts: 3, px: 912 }, classements,
    styles: Object.fromEntries(CLES.map((k, i) => [k, { n: rangees[i].reduce((t, x) => t + x.n, 0), joueurs: rangees[i].length, principal: i % 3, capas: STYLES_ESSAI[k].capas }])),
    profils: noms.map((nom, i) => ({ id: i, nom, styles: Object.fromEntries(CLES.map((k, j) => [k, rangees[j].findIndex((x) => x.i === i), rangees[j]]).filter(([, r]) => r >= 0).map(([k, r, l]) => [k, [l[r].n, r + 1, l.length]])) })),
  }
}

// Comme le serveur : « depuis le début » n'a ni comparaison ni moyenne
function statsDe (req, s) {
  if (!req.url.includes('gran=tout')) return s
  const seul = (v) => [v[0], 0, 0]
  return {
    ...s, moyenne_sur: 0, periode: { ...s.periode, debut: '2021-01-01T00:00:00' }, chiffres: Object.fromEntries(Object.entries(s.chiffres).map(([k, v]) => [k, seul(v)])),
    courbe: [2021, 2022, 2023, 2024, 2025, 2026].map((a, i) => ({ debut: a + '-01-01', n: s.courbe[i].n })),
    ...(s.evenements && { evenements: [...seul(s.evenements), 0], appels_mh: [...seul(s.appels_mh), 0] }),
  }
}

const coterieOut = (c, withHooks) => {
  const o = { ...c, mp_link: `https://games.mountyhall.com/mountyhall/Messagerie/MH_Messagerie.php?cat=3&dest=${activeMembers(c.id).join(',')}`, px_link: null }
  if (withHooks) o.hooks = db.hooks[c.id] || []
  return o
}
const partagesOf = (cid) => db.partages[cid] || []
const myPartage = (cid) => partagesOf(cid).find((p) => p.user_id === currentUser.id && !p.end)
const isAdmin = (cid) => !!(myPartage(cid) && myPartage(cid).admin && !myPartage(cid).pending)
const entry = (p) => ({ partage: { ...p }, nom: troll(p.user_id)?.nom || '?', blason_uri: troll(p.user_id)?.blason_uri || null })

const routes = [
  ['POST', /^\/mock\/reset$/, () => { resetDb(); currentUser = ME; return [200, {}] }, { public: true }],
  ['GET', /^\/login$/, (req, res) => {
    currentUser = ME
    res.setHeader('Set-Cookie', `sciz_session=${fakeJwt(ME)}; Path=/; SameSite=Lax`)
    res.statusCode = 302
    res.setHeader('Location', '/voliere')
    res.end()
  }, { public: true, raw: true }],
  ['POST', /^\/login_as\/(\d+)$/, (req, res, [id]) => {
    const t = [ME, ...MAISONNEE].find((x) => x.id === +id)
    if (!t) return [401, { message: 'Autorisation requise' }]
    currentUser = t
    res.setHeader('Set-Cookie', `sciz_session=${fakeJwt(t)}; Path=/; SameSite=Lax`)
    return [200, {}]
  }],
  ['GET', /^\/maisonnee$/, () => [200, { maisonnee: [ME, ...MAISONNEE].filter((t) => t.id !== currentUser.id) }]],

  // Coteries
  ['GET', /^\/groups(\/.*)?$/, (req, res, [path = '']) => {
    const mine = db.coteries.filter((c) => myPartage(c.id))
    const perso = mine.find((c) => !c.grouped) || db.coteries[0]
    const actifs = mine.filter((c) => c.grouped && !myPartage(c.id).pending)
    const invites = path.includes('withinvites') ? mine.filter((c) => c.grouped && myPartage(c.id).pending) : []
    const wh = path.includes('withhooks')
    return [200, { coterie_perso: coterieOut(perso, wh), coteries: actifs.map((c) => coterieOut(c, wh)), invitations: invites.map((c) => coterieOut(c, wh)), admin: currentUser.id === 104001 }]
  }],
  ['GET', /^\/echos$/, () => [200, Object.fromEntries(db.coteries.filter((c) => c.grouped && myPartage(c.id)).slice(0, 1).map((c) => [c.id, echosOut(c.id).echos.filter((e) => e.moi && !e.lu && !e.expire).length]))]],
  ['GET', /^\/echos\/(\d+)$/, (req, res, [cid]) => [200, echosOut(cid)]],
  ['POST', /^\/echos\/(\d+)$/, (req, res, [cid], b) => {
    const e = b.id ? ECHOS.echos.find((x) => x.id === b.id) : { id: Date.now(), creation: '2026-12-28T12:00' }
    Object.assign(e, b, { id: e.id, lus: [] }); if (!b.id) ECHOS.echos.push(e)
    return [200, echosOut(cid)]
  }],
  ['DELETE', /^\/echos\/(\d+)\/(\d+)$/, (req, res, [cid, id]) => { ECHOS.echos = ECHOS.echos.filter((e) => e.id !== Number(id)); return [200, echosOut(cid)] }],
  ['GET', /^\/echos\/(\d+)\/proies$/, (req, res, [cid]) => { const e = echosOut(cid); return [200, { membres: e.membres, groupes: e.groupes, echos: [{ cle: '2027-01-02T01:00:00.000001', le: '02/01 01h00', groupes: [], proies: 2, trolls: [e.membres[0].id, e.membres[1].id] }] }] }],
  ['POST', /^\/echos\/(\d+)\/proies$/, (req, res, [cid], b) => { const t = echosOut(cid).membres[0]; return [200, { proies: b.mobs.map((m) => [m.id, t.id]) }] }],
  ['POST', /^\/echos\/(\d+)\/ordre$/, (req, res, [cid], b) => { ECHOS.echos.sort((x, y) => b.indexOf(x.id) - b.indexOf(y.id)); return [200, echosOut(cid)] }],
  ['POST', /^\/echos\/(\d+)\/lu$/, (req, res, p, b) => { ECHOS.echos.forEach((e) => { if (b.includes(e.id)) e.lus.push(currentUser.id) }); return [200, { non_lus: 0 }] }],
  ['POST', /^\/echos\/(\d+)\/groupes$/, (req, res, [cid], b) => { const g = ECHOS.groupes.find((x) => x.id === b.id); if (g) Object.assign(g, b); else ECHOS.groupes.push({ ...b, id: Date.now() }); return [200, echosOut(cid)] }],
  ['DELETE', /^\/echos\/(\d+)\/groupes\/(\d+)$/, (req, res, [cid, id]) => { ECHOS.groupes = ECHOS.groupes.filter((g) => g.id !== Number(id)); return [200, echosOut(cid)] }],
  ['GET', /^\/discord$/, () => [200, [{ id: '1', nom: 'grumf', ping: 'alertes' }]]],
  ['POST', /^\/discord\/(\d+)$/, (req, res, p, b) => [200, [{ id: '1', nom: 'grumf', ping: b.ping }]]],
  ['DELETE', /^\/discord\/(\d+)$/, () => [200, []]],
  ['POST', /^\/discord\/code$/, () => [200, { code: 'MTA0MDAx.exemple', minutes: 10 }]],
  ['GET', /^\/shares\/(\d+)$/, (req, res, [id]) => {
    const list = partagesOf(+id).filter((p) => !p.end)
    if (!myPartage(+id)) return [401, { message: 'Autorisation requise' }]
    return [200, [{
      admins: list.filter((p) => p.admin && !p.pending).map(entry),
      users: list.filter((p) => !p.admin && !p.pending).map(entry),
      pending: list.filter((p) => p.pending).map(entry),
    }].map((x) => (myPartage(+id)?.admin ? Object.fromEntries(Object.entries(x).map(([k, l]) => [k, k === 'pending' ? l : l.map((e, i) => ({ ...e, appels: { profil4: i ? httpDate(Date.now() - 3600e3 * (i + 1)) : null, vue2: httpDate(Date.now() - 600e3), dyn24: 3 + i * 7, limite: 16, limite_sta: 6, sta24: i, cle: i !== 2 } }))])) : x))[0]]
  }],
  ['POST', /^\/shares\/(\d+)\/appel\/(\d+)\/(\w+)$/, (req, res, m, body) => {
    if (!body?.force && +m[1] % 2) return [409, { message: 'Krok : 17/16 appels dynamiques en 24 h.', depasse: true, faits: 1, permis: 4 }]
    return [200, { message: 'Appel à ' + m[2] + ' effectué', dyn24: 17, quand: httpDate(Date.now()) }]
  }],
  ['GET', /^\/users\/(\d+)$/, (req, res, [id]) => {
    const inside = new Set(partagesOf(+id).filter((p) => !p.end).map((p) => p.user_id))
    return [200, [...TROLLS, ...OTHERS].filter((t) => t.id !== currentUser.id && !inside.has(t.id))]
  }],
  ['POST', /^\/group\/create$/, (req, res, m, body) => {
    const id = Math.max(...db.coteries.map((c) => c.id)) + 1
    db.coteries.push({ id, nom: body.nom, desc: body.desc, blason_uri: body.blason_uri, grouped: true })
    db.partages[id] = [{ id: Date.now(), coterie_id: id, user_id: currentUser.id, admin: true, pending: false, end: null, start: httpDate(parisWall()), sharingEvents: true, sharingProfile: true, sharingView: true, hookPropagation: true }]
    db.hooks[id] = ['Discord', 'Miaou', 'Mountyzilla', 'Hangouts'].map((type, i) => ({ id: id * 10 + i, coterie_id: id, type, jwt: null, last_event_id: 0, format: null, channel_id: null }))
    return [200, { message: 'Coterie créée' }]
  }],
  ['POST', /^\/group\/(\d+)$/, (req, res, [id], body) => {
    const c = db.coteries.find((x) => x.id === +id)
    const admin = isAdmin(+id)
    if (admin) for (const k of ['nom', 'desc', 'blason_uri']) if (body[k] != null) c[k] = body[k]
    if (admin && 'filtres' in body && c.grouped) c.filtres = body.filtres
    if (admin && 'messages' in body) c.messages = body.messages
    if (body.partages && !c.grouped) {
      for (const u of [...body.partages.admins, ...body.partages.users]) {
        const p = partagesOf(+id).find((x) => x.user_id === currentUser.id && !x.end)
        if (u.partage.user_id === currentUser.id && p && 'filtres' in u.partage) p.filtres = u.partage.filtres
      }
    }
    if (body.partages && c.grouped) {
      const P = body.partages
      if (admin) {
        for (const uid of P.pendingToAdd || []) {
          if (!partagesOf(+id).some((p) => p.user_id === uid && !p.end)) {
            db.partages[id].push({ id: Date.now() + uid, coterie_id: +id, user_id: uid, admin: false, pending: true, end: null, start: null, sharingEvents: true, sharingProfile: true, sharingView: true, hookPropagation: true })
          }
        }
        // Comme le serveur réel : seuls les partages actifs (non « pending ») peuvent être expirés
        for (const uid of P.toExpire || []) {
          const p = partagesOf(+id).find((x) => x.user_id === uid && !x.end)
          if (p) p.end = httpDate(parisWall())
        }
      }
      for (const u of [...(P.admins || []), ...(P.users || [])]) {
        const p = partagesOf(+id).find((x) => x.user_id === u.partage.user_id && !x.pending && !x.end)
        if (!p) continue
        if (admin) {
          const admins = partagesOf(+id).filter((x) => x.admin && !x.pending && !x.end)
          if (!(p.admin && admins.length <= 1)) p.admin = u.partage.admin
          p.hookPropagation = u.partage.hookPropagation
        }
        if (p.user_id === currentUser.id) Object.assign(p, { sharingEvents: u.partage.sharingEvents, sharingProfile: u.partage.sharingProfile, sharingView: u.partage.sharingView, sharingInventaire: u.partage.sharingInventaire, sharingInventaireGuilde: u.partage.sharingInventaireGuilde, hookPropagation: u.partage.hookPropagation, ...('filtres' in u.partage ? { filtres: u.partage.filtres } : {}) })
      }
    }
    return [200, { message: 'Coterie mise à jour' }]
  }],
  ['DELETE', /^\/group\/(\d+)$/, (req, res, [id]) => {
    if (!isAdmin(+id)) return [401, { message: 'Autorisation requise' }]
    db.coteries = db.coteries.filter((c) => c.id !== +id)
    return [200, { message: 'Coterie supprimée !' }]
  }],
  ['POST', /^\/share\/invite\/(\d+)$/, (req, res, [id], body) => {
    const p = myPartage(+id)
    if (!p || !p.pending) return [401, { message: 'Autorisation requise' }]
    Object.assign(p, { pending: false, start: httpDate(parisWall()), sharingEvents: body.sharingEvents, sharingProfile: body.sharingProfile, sharingView: body.sharingView })
    return [200, { message: 'Invitation acceptée' }]
  }],
  ['DELETE', /^\/share\/invite\/(\d+)$/, (req, res, [id]) => {
    const p = myPartage(+id)
    if (!p || !p.pending) return [401, { message: 'Autorisation requise' }]
    p.end = httpDate(parisWall())
    return [200, { message: 'Invitation déclinée' }]
  }],
  ['DELETE', /^\/shares\/(\d+)$/, (req, res, [id]) => {
    const p = myPartage(+id)
    const admins = partagesOf(+id).filter((x) => x.admin && !x.pending && !x.end)
    if (!p || (p.admin && admins.length <= 1)) return [400, { message: 'Partage non supprimé' }]
    p.end = httpDate(parisWall())
    return [200, { message: 'Partage supprimé' }]
  }],

  // Hooks
  ['POST', /^\/hook\/renew\/(\d+)$/, (req, res, [id]) => {
    for (const list of Object.values(db.hooks)) {
      const h = list.find((x) => x.id === +id)
      if (h) { h.jwt = `eyJmb2NrIjoibW9jayJ9.${h.type.toLowerCase()}${h.coterie_id}r${Date.now() % 10000}.signature`; return [200, { message: 'Hook renouvelé' }] }
    }
    return [401, { message: 'Autorisation requise' }]
  }],

  // Notifications desktop (clé d'exemple)
  ['POST', /^\/desktop\/etat$/, () => [200, { cle: 'BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4', coteries: db.desktop || [], alertes: db.desktopAlertes || [] }]],
  ['POST', /^\/desktop$/, (req, res, m, body) => [200, { coteries: db.desktop = body.coteries, alertes: db.desktopAlertes = body.alertes }]],
  ['POST', /^\/desktop\/test$/, () => [200, {}]],
  ['POST', /^\/desktop\/oublier$/, () => { db.desktop = []; return [200, {}] }],

  // Profil
  ['GET', /^\/admin\/coteries$/, () => [200, { coteries: db.coteries.filter((c) => c.grouped).map(({ id, nom }) => ({ id, nom })) }]],
  ['GET', /^\/admin\/users/, () => [200, { users: [{ id: 104002, nom: 'Exemple' }] }]],
  ['GET', /^\/profil$/, () => [200, db.profil]],
  ['POST', /^\/profil$/, (req, res, m, body) => {
    const s = parseInt(body.session, 10)
    if (!(s >= 1 && s <= 24) || typeof body.user_mail !== 'string' || typeof body.pwd_mh !== 'string') return [400, { message: 'Une erreur est survenue...' }]
    Object.assign(db.profil, { user_mail: body.user_mail.trim(), session: s, pwd_mh: body.pwd_mh.trim(), max_sp_dyn: Math.max(0, Math.min(16, parseInt(body.max_sp_dyn, 10))) })
    return [200, { message: 'Profil sauvegardé !' }]
  }],
  // Statistiques : toujours les mêmes, quelle que soit la période
  ['GET', /^\/stats\/trolls$/, () => [200, STATS.trolls]],
  ['GET', /^\/stats\/coterie\/(\d+)$/, () => [200, coterieStats()]],
  ['GET', /^\/stats$/, (req) => [200, { ...statsDe(req, STATS.stats), actifs: 395, styles: STYLES_ESSAI }]],
  ['GET', /^\/mes-stats$/, (req) => [200, { ...statsDe(req, STATS.moi), styles: { frappe: [1662, 182, 366], tank: [5, 350, 371], esquive: [12, 343, 386], protege: [4, 83, 207], soin: [631, 5, 124], envoute: [26, 45, 268], eclaire: [13, 149, 350], voyage: [22, 265, 364], trappe: [4, 20, 90], support: [15, 12, 126], booste: [9, 60, 210], pille: [20, 40, 347] } }]],
  ['DELETE', /^\/profil$/, () => [200, { message: 'Profil supprimé !' }]],
  ['GET', /^\/calls\/(\d+)$/, (req, res, [page]) => [200, { total: CALLS.length, depuis_toujours: CALLS.length + 1843, jours: 30, calls: CALLS.slice((page - 1) * 10, page * 10) }]],
  ['POST', /^\/mh_sp_call\/(\w+)$/, (req, res, [script]) => {
    if (!['profil4', 'vue2'].includes(script)) return [400, { message: 'Une erreur est survenue...' }]
    if (db.profil.count_sp_dyn >= 24) return [401, { message: 'Maximum de 24 appels aux scripts dynamiques par jour atteint...' }]
    db.profil.count_sp_dyn++
    CALLS.unshift({ user_id: ME.id, nom: script === 'vue2' ? 'Vue2' : 'Profil4', type: 'Dynamique', time: httpDate(parisWall()), status: 0, manual: true })
    return [200, { message: `Appel a ${script} effectué !` }]
  }],

  // Bestiaire
  ['POST', /^\/mobs$/, (req, res, m, body) => {
    const q = (body.search || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')
    return [200, MOB_LIST.filter((x) => x.nom.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').includes(q))]
  }],
  ['POST', /^\/diplomatie\/(\d+)\/statuts$/, (req, res, p, body) => { CARTE.coterie.statuts = body.map((s, i) => ({ ...s, cle: s.cle || 'c' + (i + 1) })); return [200, CARTE.coterie.statuts] }],
  ['GET', /^\/diplomatie\/cherche$/, (req) => { const p = new URL(req.url, 'http://x').searchParams; return [200, p.get('genre') === 'monstre' ? [{ cible: '8101077', nom: 'Daemonite [Novice]' }, { cible: '8101403', nom: 'Capitan [Novice]' }] : p.get('genre') === 'guilde' ? [{ cible: '77', nom: 'Les Essais' }] : [{ cible: '105010', nom: 'Trõll 10' }]] }],
  ['POST', /^\/diplomatie\/(\d+)$/, (req, res, p, body) => {
    const d = CARTE.coterie.diplomatie
    for (const cible of ['espece', 'sortes'].includes(body.genre) ? [body.cible] : [...new Set(String(body.cible).match(/\d+/g) || [])].map((c) => String(Number(c)))) {
      const i = d.findIndex((l) => l.genre === body.genre && l.cible === cible)
      const l = { id: i < 0 ? 90 + d.length : d[i].id, auteur: 'Grümf le Vaillant', ...body, cible, nom: ['espece', 'sortes'].includes(body.genre) ? cible : cible === '105010' ? 'Trõll 10' : 'n° ' + cible }
      i < 0 ? d.push(l) : d.splice(i, 1, l)
    }
    return [200, d]
  }],
  ['POST', /^\/diplomatie\/(\d+)\/lot$/, (req, res, p, body) => {
    const d = CARTE.coterie.diplomatie
    CARTE.coterie.diplomatie = body.retire ? d.filter((l) => !body.ids.includes(l.id)) : d.map((l) => (body.ids.includes(l.id) ? { ...l, statut: body.statut } : l))
    return [200, CARTE.coterie.diplomatie]
  }],
  ['DELETE', /^\/diplomatie\/(\d+)\/(\d+)$/, (req, res, [, id]) => { CARTE.coterie.diplomatie = CARTE.coterie.diplomatie.filter((l) => l.id !== Number(id)); return [200, CARTE.coterie.diplomatie] }],
  ['GET', /^\/carte\/stations$/, () => [200, CARTE.stations]],
  ['GET', /^\/carte\/lieux$/, () => [200, CARTE.lieux]],
  ['GET', /^\/carte\/communautaire$/, () => [200, { ...CARTE.coterie, partagent: undefined, trolls: [], tresors: [], champignons: [], pieges: [], diplomatie: [], admin: false, monstres: CARTE.coterie.monstres.filter((m) => !m.suivant).map(({ id, nom, age, niv, famille, x, y, n, vu }, i) => ({ id, nom: i % 400 ? nom : 'Grosse Liche', age, niv, famille, x, y, n, vu: Math.floor(vu / 1440) * 1440 })) }]],
  ['GET', /^\/carte\/communautaire\/(\w+)\/(\d+)$/, (req, res, [, id]) => [200, { titre: `Grosse Liche [Antédiluvienne] (${id})`, lien: 'https://games.mountyhall.com', blason: null, lignes: [['Famille', 'Mort-Vivant'], ['Niveau', '70 à 74']] }]],
  ['GET', /^\/carte\/(\d+)$/, (req, res, [cid]) => (myPartage(cid) || (cid === '0' && currentUser.id === 104001) ? [200, req.url.includes('pres=') ? { ...CARTE.coterie, chasse: cid > 1, monstres: CARTE.coterie.monstres.slice(0, 5), partiel: true } : { ...CARTE.coterie, chasse: cid > 1 }] : [401, { message: 'Autorisation requise' }])],
  ['GET', /^\/carte\/(\d+)\/(\w+)\/(\d+)$/, (req, res, [, genre, id]) => (genre === 'champignons' ? [404, { message: 'La coterie ne sait rien de plus.' }]
    : [200, { titre: `Exemple (${id})`, vu: ['lieux', 'pieges'].includes(genre) ? null : { quand: '2026-12-23T11:26:57', par: 'Guldur (64130)' }, lien: genre === 'monstres' ? 'https://games.mountyhall.com' : null, blason: genre === 'monstres' ? 'https://www.mountyhall.com/images/Monstres/VB_BoujDla.jpg' : null, lignes: genre === 'lieux' ? [['Destination', '20 / 5 / -40'], ['Origine', '3 / 4 / -5']] : genre === 'trolls' ? [['Race', 'Durakuir'], ['Niveau', '42'], ['Points de vie', '180 / 240'], ['Attaque', '12D6 +8 +2'], ['Esquive', '14D6 +3 -4'], ['Dégâts', '9D3 +12 +4'], ['Vue', '7 +2'], ['Profil du', '17/12/2026 à 10h33']]
      : [['Famille', 'Monstre'], ['Blessure', '20%, vie 187 à 194'], ['Niveau', '24'], ['PV', '230 à 250'], ['ATT', '8 à 9D6'], ['ESQ', '1D6 au plus'], ['DEG', '12 à 13D3'], ['REG', '15 à 16D3'], ['ARM', '1D3 au plus'], ['ARMP', '16'], ['ARMM', '1 au plus'], ['VUE', '6 à 7'], ['MM', '100 au plus'], ['RM', '10600 à 12500'], ['Capacité', 'Spores : Esquive | Dégâts | Régénération | Vue, 2 tours'], ['Attaques par tour', '1'], ['Vitesse', 'Lente'], ['Voit le caché', 'non'], ['Attaque à distance', 'oui'], ['Attaque magique', 'non'], ['Dernières infos', '01/10/2026 à 10h33']] }])],
  ['GET', /^\/nbCDM$/, () => [200, 48213]],
  ['GET', /^\/trollarium\/cherche/, (req) => {
    const q = (new URL(req.url, 'http://x').searchParams.get('q') || '').toLowerCase()
    return [200, [ME, ...MAISONNEE, ...TROLLS].filter((t, i, l) => l.findIndex((u) => u.id === t.id) === i && (t.nom.toLowerCase().includes(q) || String(t.id).startsWith(q))).slice(0, 20).map((t) => ({ id: t.id, nom: t.nom, race: t.race || 'Kastar', niv: t.niv || 30 }))]
  }],
  ['GET', /^\/trollarium\/(\d+)\/mail\/(\d+)$/, (req, res, [cid, id]) => [200, { sujet: '[MountyHall] Résultat de votre Projectile Magique', texte: 'Vous avez utilisé le sortilège Projectile Magique sur Krok Mâchefer (104003).\nJet d\'attaque : 52\nDégâts : 40, il ne perd que 31 points de vie.', time: new Date().toISOString().slice(0, 19).replace('T', ' '), owner_nom: 'Grümf le Vaillant' }]],
  ['GET', /^\/trollarium\/(\d+)\/ennemis$/, (req, res, [cid]) => [200, +cid > 1 ? TROLLS.slice(1, 6).map((t, i) => ({ id: t.id, nom: t.nom, statut: i < 3 ? 'ennemi' : 'surveille' })) : []]],
  ['GET', /^\/trollarium\/(\d+)\/raccourcis$/, (req, res, [cid]) => {
    if (cid === '0' && currentUser.id === 104001) return [200, { membres: [], statuts: [] }]
    if (!myPartage(+cid)) return [401, { message: 'Autorisation requise' }]
    const membres = partagesOf(+cid).filter((p) => !p.pending && !p.end).map((p) => [ME, ...MAISONNEE, ...TROLLS].find((t) => t.id === p.user_id)).filter(Boolean)
    const groupe = +cid !== 1
    return [200, { membres: membres.map((t) => ({ id: t.id, nom: t.nom })),
      statuts: groupe ? [{ cle: 'ennemi', label: 'Ennemi', couleur: '#e00022', type: 'ennemi' }, { cle: 'surveille', label: 'À surveiller', couleur: '#f08c00', type: 'ennemi' }] : [] }]
  }],
  ['GET', /^\/trollarium\/(\d+)\/(\d+)$/, (req, res, [cid, id]) => {
    if (!(cid === '0' && currentUser.id === 104001) && !myPartage(+cid)) return [401, { message: 'Autorisation requise' }]
    const t = [ME, ...MAISONNEE, ...TROLLS].find((u) => u.id === +id)
    if (!t) return [404, { message: 'Cette coterie ne sait rien de ce trõll' }]
    const profil = [ME, ...MAISONNEE].some((u) => u.id === +id)
    const sec = (d) => httpDate(parisWall(Date.now() - d * 60000))
    return [200, {
      troll: { id: t.id, nom: t.nom, race: 'Kastar', niv: 32, guilde_id: 77, guilde: 'Les Essais', blason: null },
      fiche: { pdv: 187, base_pdv_min: 200, base_pdv_max: 200, bonus_pdv_phy: 10, bonus_pdv_mag: 0, pa: 4, next_dla: sec(-200), fatigue: 3, base_concentration: 5, pos_x: -12, pos_y: 34, pos_n: -40, pi: 8000, pi_disp: 120, gg: 239,
        base_att_min: 12, base_att_max: 12, bonus_att_phy: 4, bonus_att_mag: 2, base_esq_min: 9, base_esq_max: 9, bonus_esq_phy: -1, base_deg_min: 10, base_deg_max: 10, bonus_deg_phy: 6, bonus_deg_mag: 3,
        base_reg_min: 4, base_reg_max: 4, bonus_reg_mag: 2, base_arm_min: 8, base_arm_max: 8, bonus_arm_phy: 9, base_vue_min: 6, base_vue_max: 6, bonus_vue_mag: 1, base_mm_min: 400, base_mm_max: 400, base_rm_min: 450, base_rm_max: 450, bonus_rm_mag: 30,
        base_tour_min: 690, bonus_tour_phy: 5, bonus_tour_mag: -20, malus_poids_phy: 20, malus_poids_mag: 0, tour: 695, camouflage: true, nb_parade_prog: 1 },
      capacites: [{ type: 'Compétence', nom: 'Botte Secrète', niv: 1, percent: 90, values: null }, { type: 'Compétence', nom: 'Botte Secrète', niv: 2, percent: 85, values: null },
        { type: 'Compétence', nom: 'Connaissance des Monstres', niv: 1, percent: 90, values: null }, { type: 'Compétence', nom: 'Connaissance des Monstres', niv: 2, percent: 90, values: null }, { type: 'Compétence', nom: 'Connaissance des Monstres', niv: 3, percent: 78, values: null },
        { type: 'Compétence', nom: 'Course', niv: 1, percent: 90, values: null },
        { type: 'Sortilège', nom: 'Projectile Magique', niv: 1, percent: 90, values: 'Att 12D6 | Deg 6D3' }, { type: 'Sortilège', nom: 'Identification des Trésors', niv: 1, percent: 80, values: null }, { type: 'Sortilège', nom: 'Identification des Trésors', niv: 2, percent: 80, values: null }],
      sources: { sp4: sec(40), aa: null, vu: [sec(10), 'Krok Mâchefer'], depuis_aa: [] },
      profil,
      equipement: !profil ? [] : [{ id: 1, nom: 'Casque à cornes', type: 'Casque', templates: 'du Rat', effet: 'ATT : +0\\+1 | Armure : +2 | VUE : -1', poids: '5', equipe: 1 },
        { id: 2, nom: 'Gourdin clouté', type: 'Arme (1 main)', templates: '', effet: 'ATT : -1 | DEG : +4\\+2 | TOUR : +30 min', poids: '12.5', equipe: 16 },
        { id: 3, nom: 'Anneau magique', type: 'Anneau', templates: 'du Temps', effet: 'TOUR : -30 min | RM : +5 %', poids: '2.5', equipe: 64 },
        { id: 4, nom: 'Armure d\'anneaux', type: 'Armure', templates: 'de l\'Ours en Mithril', effet: 'ESQ : -4\\-1 | PV : +5 | Armure : +8 | RM : +180 %', poids: '40', equipe: 4 },
        { id: 5, nom: 'Talisman d\'Obsidienne', type: 'Talisman', templates: 'du Temps', effet: 'REG : -4\\+2 | TOUR : +30 min', poids: '2.5', equipe: 2 },
        { id: 6, nom: 'Boursin', type: 'Conteneur', templates: '', effet: 'Cette énorme bourse en cuir…', poids: '3', equipe: 92 },
        { id: 7, nom: 'Jambières en maille', type: 'Bottes', templates: 'de la Salamandre', effet: 'REG : +0\\+1 | Armure : +3\\+3', poids: '10', equipe: 32 }],
      mouches: !profil ? [] : [{ id: 1, nom: 'Bzzz', type: 'Vertie', age: 120, presence: 'LA' }, { id: 2, nom: '', type: 'Rivatant', age: 33, presence: 'LA' }, { id: 3, nom: 'Zinzin', type: 'Héros', age: 800, presence: 'LA' }],
      suivants: !profil ? [] : [{ id: 960321, nom: 'Gowap Apprivoisé', pos_x: -12, pos_y: 34, pos_n: -40, vu: sec(60) }],
      jets: profil ? [] : [
        { event_id: 1, time: sec(300), type: 'Projectile magique', attaque: true, autre: 'Krok Mâchefer', att: 52, esq: 31, deg: 40, pdv: 31, vie: 120, sr: 45, resi: null, stab: null, par: null, ref: null },
        { event_id: 2, time: sec(900), type: 'Attaque normale', attaque: true, autre: 'Gruik', att: 61, esq: 70, deg: null, pdv: null, resi: null, stab: null, par: null, ref: null },
        { event_id: 3, time: sec(2000), type: 'Projectile magique', attaque: false, autre: 'Krok Mâchefer', att: 80, esq: 44, deg: 33, pdv: 25, resi: 58, sr: 50, stab: null, par: null, ref: null }],
    }]
  }],
  ['POST', /^\/bestiaire$/, (req, res, m, body) => [200, { bestiaire: bestiaire(body.name, body.age), espece: body.name.split(' ')[0] }]],

  // Événements
  ['GET', /^\/events\/(\d+)\/(\d+)\/(\d+)\/(\d+)(\/revert)?$/, (req, res, [cid, limit, offset, last, revert]) => {
    const toutes = cid === '0' && currentUser.id === 104001
    const une = +new URL(req.url, 'http://x').searchParams.get('coterie')
    if (toutes) cid = une || 0
    else if (!myPartage(+cid) || myPartage(+cid).pending) return [401, { message: 'Autorisation requise' }]
    maybeNewEvent()
    const members = toutes && !une ? { has: () => true } : new Set(partagesOf(+cid).filter((p) => !p.pending && !p.end && p.sharingEvents).map((p) => p.user_id))
    let list = db.events.filter((e) => members.has(e.event.owner_id))
    const args = new URL(req.url, 'http://x').searchParams
    const types = args.get('types')
    if (args.get('numero')) list = list.filter((e) => (e.event.owner_id + ' ' + e.repr).match(/\d+/g).includes(args.get('numero')))
    if (types) list = list.filter((e) => types.split(',').includes(e.event.sciz_type))
    const lastTime = +last
    if (lastTime) {
      const wall = parisWall(lastTime) // = datetime.fromtimestamp() côté serveur (heure de Paris)
      list = list.filter((e) => (revert ? Date.parse(e.event.time) <= wall : Date.parse(e.event.time) > wall))
    }
    list.sort((a, b) => Date.parse(b.event.time) - Date.parse(a.event.time) || b.event.id - a.event.id)
    return [200, { events: list.slice(+offset, +offset + Math.min(+limit, 100)) }]
  }],
  ['DELETE', /^\/events\/(\d+)$/, (req, res, [id]) => {
    const e = db.events.find((x) => x.event.id === +id)
    if (!e || e.event.owner_id !== currentUser.id) return [401, { message: 'Autorisation requise' }]
    db.events = db.events.filter((x) => x !== e)
    return [200, { message: 'Événement supprimé !' }]
  }],
]

function authOk (req) {
  const h = req.headers.authorization
  if (!h) return false
  try {
    const p = JSON.parse(Buffer.from(h.split('.')[1], 'base64url').toString())
    return p.exp * 1000 > Date.now()
  } catch { return false }
}

function readBody (req) {
  return new Promise((resolve) => {
    let s = ''
    req.on('data', (c) => { s += c })
    req.on('end', () => { try { resolve(s ? JSON.parse(s) : {}) } catch { resolve({}) } })
  })
}

function middleware () {
  return async (req, res, next) => {
    const url = new URL(req.url, 'http://x')
    if (!url.pathname.startsWith('/api/')) return next()
    const path = url.pathname.slice(4)
    for (const [method, re, handler, opts = {}] of routes) {
      const m = path.match(re)
      if (!m || req.method !== method) continue
      if (!opts.public && !authOk(req)) {
        res.statusCode = 401
        res.setHeader('Content-Type', 'application/json')
        return res.end(JSON.stringify({ msg: 'Token has expired' }))
      }
      const body = ['POST', 'DELETE'].includes(method) ? await readBody(req) : {}
      await new Promise((r) => setTimeout(r, 120 + Math.random() * 250))
      const out = handler(req, res, m.slice(1), body)
      if (opts.raw) return
      const [status, data] = out
      res.statusCode = status
      res.setHeader('Content-Type', 'application/json')
      return res.end(JSON.stringify(data))
    }
    if (url.pathname === '/api/login/callback') return next()
    res.statusCode = 404
    res.setHeader('Content-Type', 'application/json')
    res.end(JSON.stringify({ message: 'Route inconnue (mock)' }))
  }
}

export default function mockApi () {
  return {
    name: 'sciz-mock-api',
    configureServer (server) { server.middlewares.use(middleware()) },
    configurePreviewServer (server) { server.middlewares.use(middleware()) },
  }
}
