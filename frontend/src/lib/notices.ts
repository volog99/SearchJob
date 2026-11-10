// Un solo avviso per errore: la pagina che mostra già il suo errore lo segna qui, e l'osservatore delle
// azioni (ActionWatcher) non ne aggiunge un secondo per lo stesso clic.

export const NOTICE_WINDOW = 5000 // ms: il registro dell'azione arriva poco dopo l'errore della pagina

let lastErrorAt = Number.NEGATIVE_INFINITY

export function markErrorShown(now = Date.now()) {
  lastErrorAt = now
}

export function errorShownRecently(now = Date.now()): boolean {
  return now - lastErrorAt < NOTICE_WINDOW
}
