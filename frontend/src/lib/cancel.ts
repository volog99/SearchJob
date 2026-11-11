// Attese e letture in corso legate alla sessione (F14): all'uscita si fermano tutte.
let session = new AbortController()

/** Il segnale della sessione attuale: si annulla all'uscita. */
export const sessionSignal = () => session.signal

/** All'uscita: ferma le attese (waitTask) e le letture in corso (postStream). */
export function cancelWaits() {
  session.abort()
  session = new AbortController()
}
