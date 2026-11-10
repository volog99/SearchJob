// Un solo avviso per errore: la pagina che mostra già il suo errore lo segna qui, e l'osservatore delle
// azioni (ActionWatcher) non ne aggiunge un secondo per lo stesso clic: aggiorna quello della pagina con
// «Indaga» e «Ignora» (regola 167 e Fase 9 §M).

export const NOTICE_WINDOW = 5000 // ms: il registro dell'azione arriva poco dopo l'errore della pagina

export type Notice = { id: string; description: string }

let lastErrorAt = Number.NEGATIVE_INFINITY
let lastNotice: Notice | null = null

export function markErrorShown(now = Date.now(), notice: Notice | null = null) {
  lastErrorAt = now
  lastNotice = notice
}

export function errorShownRecently(now = Date.now()): boolean {
  return now - lastErrorAt < NOTICE_WINDOW
}

/** L'avviso d'errore della pagina mostrato da poco, da completare invece di duplicarlo. */
export function recentNotice(now = Date.now()): Notice | null {
  return errorShownRecently(now) ? lastNotice : null
}
