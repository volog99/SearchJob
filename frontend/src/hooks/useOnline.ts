// Collegamento con il server (spec 2026-11-10 §4, «Errori di rete»): dopo un errore di rete o tre 5xx di
// fila l'app è «senza connessione», riprova /health ogni 5 s (conto alla rovescia) e avvisa quando torna.
// Non scatta sui 401/403: sono risposte del server, non la sua assenza.
import { useSyncExternalStore } from "react"
import { toast } from "sonner"

import { client } from "@/client/client.gen"

export const RETRY_SECONDS = 5
const SERVER_ERRORS_BEFORE_OFFLINE = 3

type Snapshot = { online: boolean; retryIn: number }

let snapshot: Snapshot = { online: true, retryIn: 0 }
const listeners = new Set<() => void>()
let timer: ReturnType<typeof setTimeout> | undefined
let checking = false
let serverErrors = 0
let onRestored: () => void = () => {}

async function defaultCheck(): Promise<boolean> {
  try {
    const res = await client.instance.get("/api/v1/utils/health-check/", {
      timeout: 4000,
    })
    return res.status >= 200 && res.status < 300
  } catch {
    return false
  }
}
let check: () => Promise<boolean> = defaultCheck

const set = (next: Snapshot) => {
  snapshot = next
  for (const fn of listeners) fn()
}

const tick = () => {
  clearTimeout(timer)
  timer = setTimeout(() => {
    if (snapshot.online) return
    if (snapshot.retryIn <= 1) void retryNow()
    else {
      set({ online: false, retryIn: snapshot.retryIn - 1 })
      tick()
    }
  }, 1000)
}

function goOffline() {
  if (!snapshot.online) return
  set({ online: false, retryIn: RETRY_SECONDS })
  tick()
}

/** Errore di rete (nessuna risposta): si passa subito a «senza connessione». */
export function reportNetworkError() {
  serverErrors = 0
  goOffline()
}

/** Risposta 5xx: tre di fila valgono come server assente. */
export function reportServerError() {
  serverErrors += 1
  if (serverErrors >= SERVER_ERRORS_BEFORE_OFFLINE) {
    serverErrors = 0
    goOffline()
  }
}

/** Una risposta riuscita azzera il conto dei 5xx. */
export function reportSuccess() {
  serverErrors = 0
}

/** Controlla subito /health: se risponde, l'app torna collegata; altrimenti il conto riparte da 5. */
export async function retryNow() {
  if (checking || snapshot.online) return
  checking = true
  clearTimeout(timer)
  const ok = await check()
  checking = false
  if (ok) {
    set({ online: true, retryIn: 0 })
    toast.success("Connessione ripristinata")
    onRestored()
  } else {
    set({ online: false, retryIn: RETRY_SECONDS })
    tick()
  }
}

/** Il controllo di /health e cosa fare al ritorno (es. ricaricare le query): test e avvio dell'app. */
export function configureOnline(options: {
  check?: () => Promise<boolean>
  onRestored?: () => void
}) {
  if (options.check) check = options.check
  if (options.onRestored) onRestored = options.onRestored
}

/** Solo per i test. */
export function resetOnline() {
  clearTimeout(timer)
  checking = false
  serverErrors = 0
  check = defaultCheck
  onRestored = () => {}
  set({ online: true, retryIn: 0 })
}

if (typeof window !== "undefined") {
  window.addEventListener("offline", reportNetworkError)
  window.addEventListener("online", () => void retryNow())
}

const subscribe = (fn: () => void) => {
  listeners.add(fn)
  return () => listeners.delete(fn)
}
const getSnapshot = () => snapshot

export function useOnline() {
  const { online, retryIn } = useSyncExternalStore(
    subscribe,
    getSnapshot,
    getSnapshot,
  )
  return { online, retryIn, retryNow }
}
