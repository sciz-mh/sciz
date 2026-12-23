// Notifications desktop (Web Push) : réglées par navigateur, coterie par coterie.
// Le serveur n'envoie un événement qu'une fois par navigateur, même partagé dans plusieurs coteries.
import { reactive } from 'vue'
import { etatDesktop, oublierDesktop, reglerDesktop, testerDesktop } from './api'

const possible = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window
export const desktop = reactive({ possible, pret: false, bloque: false, coteries: [], alertes: [] })

const abonnement = async () => (possible ? (await (await navigator.serviceWorker.getRegistration('/'))?.pushManager.getSubscription()) || null : null)
let cle = null

export async function chargeDesktop () {
  desktop.pret = false
  const etat = await etatDesktop((await abonnement())?.endpoint || '')
  cle = etat.cle
  Object.assign(desktop, { pret: true, bloque: possible && Notification.permission === 'denied', coteries: possible && Notification.permission === 'granted' ? etat.coteries : [], alertes: etat.alertes || [] })
}

/** Règle la liste complète des coteries de ce navigateur, et celles dont il ne veut que les alertes. À appeler depuis un clic : le navigateur demande l'autorisation */
export async function regleDesktop (coteries, alertes = desktop.alertes) {
  let ab = await abonnement()
  if (coteries.length) {
    const reponse = await Notification.requestPermission()
    desktop.bloque = reponse === 'denied'
    if (reponse !== 'granted') throw new Error('Votre navigateur n\'a pas autorisé les notifications de SCIZ.')
    if (!ab) {
      await navigator.serviceWorker.register('/sw.js')
      const sw = await navigator.serviceWorker.ready
      try {
        ab = await sw.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: cle })
      } catch {
        throw new Error('Ce navigateur a refusé l\'abonnement aux notifications. Vérifiez qu\'elles ne sont pas coupées dans ses réglages.')
      }
    }
  }
  if (!ab) { desktop.coteries = []; return }
  const { endpoint, keys } = ab.toJSON()
  const regle = await reglerDesktop({ endpoint, ...keys, coteries, alertes })
  Object.assign(desktop, { coteries: regle.coteries, alertes: regle.alertes || [] })
}

/** Renvoie la dernière notification sur ce navigateur */
export const testeDesktop = async () => testerDesktop((await abonnement())?.endpoint || '')

/** Déconnexion : plus aucune notification sur ce navigateur */
export async function oublieDesktop () {
  const ab = await abonnement()
  if (!ab) return
  await Promise.allSettled([oublierDesktop(ab.endpoint), ab.unsubscribe()])
  desktop.coteries = []
}
