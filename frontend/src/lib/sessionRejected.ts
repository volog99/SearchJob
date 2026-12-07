// Utente unico: dopo un 401 la pagina di accesso rientra da sola. Se il server rifiuta anche la sessione appena
// presa, rientrare di nuovo porta a un ciclo senza fine tra «/» e «/login»: lì ci si ferma.
const LAST = "sessione_rifiutata"
const STOP = "accesso_automatico_fermo"
const WINDOW_MS = 60_000

const recent = (key: string, now: number) => {
  const at = sessionStorage.getItem(key)
  return at !== null && now - Number(at) < WINDOW_MS
}

/** Da chiamare una volta per pagina, quando un 401 la porta al login. */
export function noteRejected(now = Date.now()) {
  if (recent(LAST, now)) sessionStorage.setItem(STOP, String(now))
  sessionStorage.setItem(LAST, String(now))
}

export const autoLoginAllowed = (now = Date.now()) => !recent(STOP, now)
