// Flusso SSE del monitor. Il client generato esce quando il server chiude il flusso (ogni 25 s): il ciclo che si
// ricollega con `Last-Event-ID` sta qui. Un 401 o 403, o l'uscita dall'account in un'altra finestra, svuota e ferma.
import { useCallback, useEffect, useState } from "react"

import { type MonitorEntry, MonitorService } from "@/client"
import { autoLogin } from "@/hooks/useAuth"
import { EMPTY, reduce, type State } from "./model"

const REGULAR_MS = 250 // dopo una chiusura regolare: subito, ma mai a raffica
const ERROR_MS = 2000

export function useMonitorStream() {
  const [state, setState] = useState<State>(EMPTY)
  const [frozen, setFrozen] = useState<State | null>(null)
  const [connected, setConnected] = useState<boolean | null>(null)
  const [denied, setDenied] = useState(false)
  const [session, setSession] = useState(0)

  const clear = useCallback(() => {
    setState(EMPTY)
    setFrozen(null)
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
        // `fetch` non è nei tipi del client ma arriva al lettore SSE: serve a sapere codice e collegamento
        const transport = {
          fetch: async (request: Request) => {
            const response = await globalThis.fetch(request)
            status = response.status
            if (response.ok && !signal.aborted) {
              relogged = false
              setConnected(true)
            }
            return response
          },
        }
        try {
          const { stream } = await MonitorService.monitorStream({
            signal,
            headers: lastId ? { "Last-Event-ID": lastId } : undefined,
            sseMaxRetryAttempts: 1,
            ...transport,
            onSseError: () => {
              failed = true
            },
            onSseEvent: ({ event, data, id }) => {
              if (signal.aborted) return
              if (event === "azzera") {
                lastId = undefined
                setState(EMPTY)
              } else if (event === "evento") {
                lastId = id
                setState((s) => reduce(s, data as MonitorEntry))
              }
            },
          })
          for await (const _ of stream) {
            // le voci arrivano da onSseEvent, con nome dell'evento e id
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

  return {
    groups: (frozen ?? state).groups,
    connected,
    denied,
    deny,
    paused: frozen !== null,
    setPaused: (paused: boolean) => setFrozen(paused ? state : null),
  }
}
