// Esiti del giro corrente, dal vivo: l'elenco iniziale arriva da `/stato`, le prove nuove (anche segnate da un altro
// server) dal flusso. Una prova ripetuta o in ritardo non fa mai tornare indietro uno stato (`applyAttempt`).
import { useEffect, useState } from "react"

import { type CollaudoAttempt, CollaudoService } from "@/client"
import { useLiveStream } from "@/hooks/useLiveStream"
import { applyAttempt, type States } from "./model"

export function useCollaudoStream(
  initial: States | undefined,
  onReset: () => void,
) {
  const [states, setStates] = useState<States>({})
  useEffect(() => {
    if (!initial) return
    setStates((current) => {
      let next = current
      for (const s of Object.values(initial)) {
        for (const a of [s?.carlo, s?.capo]) if (a) next = applyAttempt(next, a)
      }
      return next
    })
  }, [initial])
  const live = useLiveStream<CollaudoAttempt>({
    open: (options) => CollaudoService.collaudoStream(options),
    entryEvent: "esito",
    onEntry: (attempt) => setStates((s) => applyAttempt(s, attempt)),
    onReset: () => {
      setStates({})
      onReset()
    },
    onClear: () => setStates({}),
  })
  /** Una prova appena salvata da qui: si vede subito, senza aspettare il flusso. */
  const record = (attempt: CollaudoAttempt) =>
    setStates((s) => applyAttempt(s, attempt))
  /** Giro nuovo: gli esiti del vecchio non devono restare sulle voci del nuovo nemmeno per un istante. */
  const reset = () => setStates({})
  return { states, record, reset, ...live }
}
