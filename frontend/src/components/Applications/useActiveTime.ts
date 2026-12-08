// Tempo attivo del capo su una candidatura (spec funzioni prima del collaudo §2.9, scelta 5a): minuti nell'app,
// stima per difetto. Conta solo con la pagina visibile e un input negli ultimi 60 secondi; i secondi si mandano
// all'uscita (o quando la scheda va in secondo piano) e restano nel database locale.
import { useEffect } from "react"

const IDLE_MS = 60_000
const INPUTS = ["pointerdown", "pointermove", "keydown", "wheel", "scroll"]
const open: symbol[] = [] // dettaglio e anteprima aperti insieme: conta solo l'ultimo aperto

export function createActiveTimer(now: () => number, visible: () => boolean) {
  let lastInput = Number.NEGATIVE_INFINITY
  let seconds = 0
  return {
    input: () => {
      lastInput = now()
    },
    tick: () => {
      if (visible() && now() - lastInput <= IDLE_MS) seconds += 1
    },
    take: () => {
      const out = seconds
      seconds = 0
      return out
    },
  }
}

function post(applicationId: string, profileId: string, seconds: number) {
  // è una stima: se il salvataggio non riesce non si disturba chi sta lavorando
  // axios usa XHR, che alla chiusura o ricarica della scheda si interrompe: fetch con keepalive no
  const base =
    (import.meta as { env?: { VITE_API_URL?: string } }).env?.VITE_API_URL ?? ""
  const token = localStorage.getItem("access_token") ?? ""
  void fetch(`${base}/api/v1/applications/${applicationId}/active-time`, {
    method: "POST",
    keepalive: true,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ profile_id: profileId, seconds }),
  }).catch(() => {})
}

export default function useActiveTime(
  applicationId: string | null,
  profileId: string,
  send: typeof post = post,
) {
  useEffect(() => {
    if (!applicationId) return
    const me = Symbol()
    open.push(me)
    const timer = createActiveTimer(
      Date.now,
      () => document.visibilityState === "visible",
    )
    const flush = () => {
      const seconds = timer.take()
      if (seconds) send(applicationId, profileId, seconds)
    }
    const hidden = () => {
      if (document.visibilityState === "hidden") flush()
    }
    for (const name of INPUTS) window.addEventListener(name, timer.input, true)
    document.addEventListener("visibilitychange", hidden)
    window.addEventListener("pagehide", flush)
    const every = setInterval(() => {
      if (open[open.length - 1] === me) timer.tick()
    }, 1000)
    return () => {
      clearInterval(every)
      for (const name of INPUTS)
        window.removeEventListener(name, timer.input, true)
      document.removeEventListener("visibilitychange", hidden)
      window.removeEventListener("pagehide", flush)
      open.splice(open.indexOf(me), 1)
      flush()
    }
  }, [applicationId, profileId, send])
}
