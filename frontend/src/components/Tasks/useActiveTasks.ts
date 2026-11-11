// Attività in corso (una query condivisa da intestazione e barra di stato) e conteggio di quelle finite
// da quando si è aperto il pannello l'ultima volta.
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"

import { type TaskOut, TasksService } from "@/client"
import { K } from "@/lib/queryKeys"
import { TASK_STARTED } from "@/lib/waitTask"

export const isRunning = (s: string) => s === "queued" || s === "running"

/** Intervallo di rilettura: solo mentre un'attività lavora; da ferma la pagina non interroga (P4). */
export const pollWhileBusy = (busy: boolean, ms: number): number | false =>
  busy ? ms : false

const activeTasksQuery = {
  queryKey: [K.tasksActive],
  queryFn: () => TasksService.activeTasks().then((r) => r.data),
  // veloce solo mentre qualcosa lavora; altrimenti un controllo ogni tanto
  refetchInterval: (q: { state: { data?: TaskOut[] } }) =>
    (q.state.data ?? []).some((t) => isRunning(t.status)) ? 1500 : 30000,
  meta: { errorToast: false }, // la barra di stato non deve far scattare avvisi
}

/** Intervallo per le query che seguono il lavoro in background (stessa cache delle attività). */
export function useBusyPoll(ms: number): number | false {
  const { data: busy = false } = useQuery({
    ...activeTasksQuery,
    select: (l: TaskOut[]) => l.some((t) => isRunning(t.status)),
  })
  return pollWhileBusy(busy, ms)
}

/** `refreshOnFinish`: a lavoro finito si rileggono una volta le pagine aperte (le riletture continue non ci sono più). */
export function useActiveTasks({ refreshOnFinish = false } = {}) {
  const queryClient = useQueryClient()
  const query = useQuery(activeTasksQuery)
  const { refetch } = query
  useEffect(() => {
    const onStart = () => refetch()
    window.addEventListener(TASK_STARTED, onStart)
    return () => window.removeEventListener(TASK_STARTED, onStart)
  }, [refetch])
  const list: TaskOut[] = query.data ?? []
  const running = list.filter((t) => isRunning(t.status))

  // «n finite»: i lavori che erano in corso e non lo sono più
  const seen = useRef<Set<string>>(new Set())
  const [finished, setFinished] = useState(0)
  const data = query.data
  useEffect(() => {
    if (!data) return
    const now = new Set(
      data.filter((t) => isRunning(t.status)).map((t) => t.id),
    )
    let done = 0
    for (const id of seen.current) if (!now.has(id)) done += 1
    if (done) setFinished((n) => n + done)
    if (done && refreshOnFinish)
      queryClient.invalidateQueries({
        predicate: (q) => q.queryKey[0] !== "tasks-active",
      })
    seen.current = now
  }, [data, refreshOnFinish, queryClient])
  return { list, running, finished, clearFinished: () => setFinished(0) }
}
