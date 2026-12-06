// Elimina con Annulla (F35): l'elemento sparisce subito dall'elenco, ma la cancellazione vera parte solo allo
// scadere dell'attesa. «Annulla» lo rimette com'era; se si chiude la pagina prima, la cancellazione parte subito
// (l'utente l'aveva chiesta). Lo stato è del modulo, non di un componente: sopravvive al cambio di pagina.
import { useSyncExternalStore } from "react"
import { toast } from "sonner"

export const UNDO_MS = 8000

type Job = {
  timer: ReturnType<typeof setTimeout>
  fire: () => void
  hide: () => void // pagina chiusa: la richiesta parte subito
  started: boolean // la cancellazione è già partita: Annulla non serve più
}
const jobs = new Map<string, Job>()
const listeners = new Set<() => void>()
let snapshot: ReadonlySet<string> = new Set()

function publish() {
  snapshot = new Set(jobs.keys())
  for (const l of listeners) l()
}

function subscribe(l: () => void) {
  listeners.add(l)
  return () => {
    listeners.delete(l)
  }
}

/** Id in attesa di cancellazione: da nascondere negli elenchi. */
export function usePendingDeletes(): ReadonlySet<string> {
  return useSyncExternalStore(
    subscribe,
    () => snapshot,
    () => snapshot,
  )
}

export function isPendingDelete(id: string): boolean {
  return jobs.has(id)
}

type Notify = (
  title: string,
  opts: {
    id: string
    duration: number
    action: { label: string; onClick: () => void }
  },
) => unknown

export function scheduleDelete(opts: {
  id: string
  title: string // es. «Documento eliminato»
  run: () => Promise<unknown> // la cancellazione vera
  onSettled?: () => void // rilettura degli elenchi, a cancellazione finita o annullata
  onError?: (error: unknown) => void
  delay?: number
  notify?: Notify
  dismissNotice?: (noticeId: string) => void // toglie l'avviso con Annulla quando la cancellazione parte
  /** Richiesta che sopravvive alla chiusura della pagina (fetch con keepalive); senza, alla chiusura parte `run`. */
  keepalive?: { url: string }
  fetcher?: typeof fetch
}): void {
  const {
    id,
    run,
    delay = UNDO_MS,
    notify = toast as unknown as Notify,
    dismissNotice = (n: string) => toast.dismiss(n),
  } = opts
  const noticeId = `elimina-${id}`
  if (jobs.has(id)) return // un secondo clic non fa partire due cancellazioni
  const settle = () => {
    jobs.delete(id)
    publish()
    opts.onSettled?.()
  }
  const fire = () => {
    const job = jobs.get(id)
    if (!job || job.started) return
    job.started = true
    clearTimeout(job.timer)
    dismissNotice(noticeId)
    run()
      .catch((e: unknown) => {
        // già sparito (404): niente da dire; ogni altro errore lo mostra chi ha chiamato
        const status = (e as { response?: { status?: number } })?.response
          ?.status
        if (status !== 404) opts.onError?.(e)
      })
      .finally(settle)
  }
  const hide = () => {
    const job = jobs.get(id)
    const { keepalive } = opts
    if (!job || job.started || !keepalive) return fire()
    job.started = true
    clearTimeout(job.timer)
    const base =
      (import.meta as { env?: { VITE_API_URL?: string } }).env?.VITE_API_URL ??
      ""
    const token =
      typeof localStorage === "undefined"
        ? ""
        : (localStorage.getItem("access_token") ?? "")
    // axios usa XHR, che alla chiusura della pagina si interrompe: fetch con keepalive no
    ;(opts.fetcher ?? fetch)(base + keepalive.url, {
      method: "DELETE",
      keepalive: true,
      headers: { Authorization: `Bearer ${token}` },
    })
      .catch(() => undefined)
      .finally(settle)
  }
  const timer = setTimeout(fire, delay)
  jobs.set(id, { timer, fire, hide, started: false })
  publish()
  notify(opts.title, {
    id: noticeId,
    duration: delay,
    action: {
      label: "Annulla",
      onClick: () => {
        const job = jobs.get(id)
        if (!job || job.started) return // già partita: non si può più annullare
        clearTimeout(job.timer)
        settle()
      },
    },
  })
}

/** Pagina chiusa o ricaricata durante l'attesa: la cancellazione chiesta parte subito. */
export function flushOnPageHide() {
  for (const job of [...jobs.values()]) job.hide()
}

if (typeof window !== "undefined") {
  window.addEventListener("pagehide", flushOnPageHide)
}
