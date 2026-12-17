// Notifications desktop : reçoit ce qu'envoie modules/desktop.py, même sans onglet SCIZ ouvert
self.addEventListener('push', (e) => {
  const { id, titre, corps } = e.data.json()
  // tag : le même événement reçu deux fois remplace sa notification au lieu d'en ajouter une
  e.waitUntil(self.registration.showNotification(titre, { body: corps, tag: 'sciz-' + id, icon: '/static/sciz-desktop.png' }))
})

self.addEventListener('notificationclick', (e) => {
  e.notification.close()
  e.waitUntil(self.clients.matchAll({ type: 'window' }).then((pages) => {
    const page = pages.find((p) => new URL(p.url).pathname === '/voliere') || pages[0]
    return page ? page.focus() : self.clients.openWindow('/voliere')
  }))
})
