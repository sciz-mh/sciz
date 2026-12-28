// Carte intégrée au jeu : MountyHall recharge sa page à chaque action. La dernière réponse s'affiche aussitôt, puis la nouvelle
// la remplace. C'est l'extension (public/sciz.js) qui la garde : le navigateur peut interdire tout stockage à un site dans un autre.
let numero = 0

export function relit (genre, cle) {
  return new Promise((resolve) => {
    const id = ++numero
    const fin = (d) => { clearTimeout(limite); window.removeEventListener('message', recoit); resolve(d) }
    const recoit = (e) => {
      if (e.source !== window.parent || e.data?.sciz_reserve !== id) return
      try { fin(JSON.parse(e.data.texte)) } catch { fin(null) }
    }
    const limite = setTimeout(() => fin(null), 1000) // extension trop ancienne pour répondre
    window.addEventListener('message', recoit)
    window.parent.postMessage({ sciz_relit: { id, genre, cle } }, '*')
  })
}

export const garde = (genre, cle, donnees) => window.parent.postMessage({ sciz_garde: { genre, cle, texte: JSON.stringify(donnees) } }, '*')
