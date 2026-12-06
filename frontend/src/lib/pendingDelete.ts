// Elimina con Annulla (F35): l'elemento sparisce subito dall'elenco, ma la cancellazione vera parte solo allo
// scadere dell'attesa. «Annulla» lo rimette com'era; se si chiude la pagina prima, la cancellazione parte subito
// (l'utente l'aveva chiesta). Lo stato è del modulo, non di un componente: sopravvive al cambio di pagina.
import { useSyncExternalStore } from "react"
import { toast } from "sonner"

export const UNDO_MS = 8000

type Job = { timer: ReturnType<typeof setTimeout>; fire: () => void }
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
}): void {
  const { id, run, delay = UNDO_MS, notify = toast as unknown as Notify } = opts
  if (jobs.has(id)) return // un secondo clic non fa partire due cancellazioni
  const fire = () => {
    const job = jobs.get(id)
    if (!job) return
    clearTimeout(job.timer)
    run()
      .catch((e: unknown) => {
        // già sparito (404): niente da dire; ogni altro errore lo mostra chi ha chiamato
        const status = (e as { response?: { status?: number } })?.response
          ?.status
        if (status !== 404) opts.onError?.(e)
      })
      .finally(() => {
        jobs.delete(id)
        publish()
        opts.onSettled?.()
      })
  }
  const timer = setTimeout(fire, delay)
  jobs.set(id, { timer, fire })
  publish()
  notify(opts.title, {
    id: `elimina-${id}`,
    duration: delay,
    action: {
      label: "Annulla",
      onClick: () => {
        const job = jobs.get(id)
        if (!job) return
        clearTimeout(job.timer)
        jobs.delete(id)
        publish()
        opts.onSettled?.()
      },
    },
  })
}

if (typeof window !== "undefined") {
  // pagina chiusa o ricaricata durante l'attesa: la cancellazione chiesta parte subito
  window.addEventListener("pagehide", () => {
    for (const job of [...jobs.values()]) job.fire()
  })
}
