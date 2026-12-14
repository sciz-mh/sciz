// File de notifications globale (affichée par App.vue avec v-snackbar-queue)
import { ref } from 'vue'

export const toasts = ref([])

function push (text, color, timeout = 4000) {
  toasts.value.push({ text, color, timeout })
}

export const notify = {
  success: (t) => push(t, 'success', 2500),
  info: (t) => push(t, 'surface-variant', 2500),
  error: (t) => push(t, 'error', 7000),
}

export async function copyText (text, message = 'Copié dans le presse-papier') {
  try {
    await navigator.clipboard.writeText(text)
    notify.info(message)
  } catch {
    // Repli pour les contextes non sécurisés
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    try {
      document.execCommand('copy')
      notify.info(message)
    } catch {
      notify.error('Impossible de copier automatiquement.')
    }
    ta.remove()
  }
}
