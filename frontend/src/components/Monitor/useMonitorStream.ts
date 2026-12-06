// Flusso SSE del monitor: il ciclo di ricollegamento sta in `useLiveStream`; qui lo stato dei gruppi e la pausa.
import { useState } from "react"

import { type MonitorEntry, MonitorService } from "@/client"
import { useLiveStream } from "@/hooks/useLiveStream"
import { EMPTY, reduce, type State } from "./model"

export function useMonitorStream() {
  const [state, setState] = useState<State>(EMPTY)
  const [frozen, setFrozen] = useState<State | null>(null)
  const { connected, denied, deny } = useLiveStream<MonitorEntry>({
    open: (options) => MonitorService.monitorStream(options),
    entryEvent: "evento",
    onEntry: (entry) => setState((s) => reduce(s, entry)),
    onReset: () => setState(EMPTY),
    onClear: () => {
      setState(EMPTY)
      setFrozen(null)
    },
  })

  return {
    groups: (frozen ?? state).groups,
    connected,
    denied,
    deny,
    paused: frozen !== null,
    setPaused: (paused: boolean) => setFrozen(paused ? state : null),
  }
}
