// Lettore SSE comune (Monitor e Collaudo). Il client generato esce quando il server chiude il flusso (ogni 25 s): il
// ciclo che si ricollega con `Last-Event-ID` sta qui. Un 401 o 403, o l'uscita dall'account in un'altra finestra,
// svuota (`onClear`) e ferma.
import { useCallback, useEffect, useRef, useState } from "react"

import { autoLogin } from "@/hooks/useAuth"

const REGULAR_MS = 250 // dopo una chiusura regolare: subito, ma mai a raffica
const ERROR_MS = 2000

type Transport = {
  signal: AbortSignal
  headers: Record<string, string> | undefined
  sseMaxRetryAttempts: number
  fetch: (request: Request) => Promise<Response>
  onSseError: () => void
  onSseEvent: (e: { event?: string; data?: unknown; id?: string }) => void
}

export type LiveStreamOptions<T> = {
  /** Apre il flusso con il servizio generato, passando le opzioni ricevute. */
  open: (options: Transport) => Promise<{ stream: AsyncIterable<unknown> }>
  /** Nome dell'evento che porta i dati (gli altri, tranne «azzera», si ignorano). */
  entryEvent: string
  onEntry: (data: T) => void
  /** Altri eventi con un nome (es. «cambiato»), senza id: non spostano il punto di ripresa. */
  onOther?: (event: string, data: unknown) => void
  /** Evento «azzera»: la vista va rifatta da capo. */
  onReset: () => void
  /** Uscita dall'account, accesso negato o rientro: lo stato del chiamante si svuota. */
  onClear: () => void
}

export function useLiveStream<T>(options: LiveStreamOptions<T>) {
  const [connected, setConnected] = useState<boolean | null>(null)
  const [denied, setDenied] = useState(false)
  const [session, setSession] = useState(0)
  const opts = useRef(options)
  opts.current = options

  const clear = useCallback(() => {
    opts.current.onClear()
    setConnected(null)
  }, [])
  const deny = useCallback(() => {
    clear()
    setDenied(true)
  }, [clear])

  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key !== null && e.key !== "access_token") return
      clear()
      if (localStorage.getItem("access_token") === null) return setDenied(true)
      setDenied(false) // rientrato, anche con un altro account: si riparte da capo
      setSession((n) => n + 1)
    }
    window.addEventListener("storage", onStorage)
    return () => window.removeEventListener("storage", onStorage)
  }, [clear])

  // biome-ignore lint/correctness/useExhaustiveDependencies: `session` fa ripartire il flusso dopo un nuovo accesso
  useEffect(() => {
    if (denied) return
    const abort = new AbortController()
    const { signal } = abort
    let timer: ReturnType<typeof setTimeout> | undefined
    const wait = (ms: number) =>
      new Promise<void>((resolve) => {
        timer = setTimeout(resolve, ms)
      })
    const run = async () => {
      let lastId: string | undefined
      let relogged = false
      while (!signal.aborted) {
        let status = 0
        let failed = false
        try {
          const { stream } = await opts.current.open({
            signal,
            headers: lastId ? { "Last-Event-ID": lastId } : undefined,
            sseMaxRetryAttempts: 1,
            // `fetch` non è nei tipi del client ma arriva al lettore SSE: serve a sapere codice e collegamento
            fetch: async (request: Request) => {
              const response = await globalThis.fetch(request)
              status = response.status
              if (response.ok && !signal.aborted) {
                relogged = false
                setConnected(true)
              }
              return response
            },
            onSseError: () => {
              failed = true
            },
            onSseEvent: ({ event, data, id }) => {
              if (signal.aborted) return
              if (event === "azzera") {
                lastId = undefined
                opts.current.onReset()
              } else if (event === opts.current.entryEvent) {
                lastId = id
                opts.current.onEntry(data as T)
              } else if (event) {
                opts.current.onOther?.(event, data)
              }
            },
          })
          for await (const _ of stream) {
            // i dati arrivano da onSseEvent, con nome dell'evento e id
          }
        } catch {
          failed = true
        }
        if (signal.aborted) return
        if (status === 401 && !relogged) {
          const again = await autoLogin()
          if (signal.aborted) return // intanto la finestra è ripartita o si è chiusa
          if (again) {
            relogged = true // utente unico: token nuovo senza password, una volta sola
            continue
          }
        }
        if (status === 401 || status === 403) return deny()
        if (failed) setConnected(false)
        await wait(failed ? ERROR_MS : REGULAR_MS)
      }
    }
    void run()
    return () => {
      abort.abort()
      clearTimeout(timer)
    }
  }, [denied, session, deny])

  return { connected, denied, deny }
}
