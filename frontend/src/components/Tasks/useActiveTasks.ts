// Attività in corso (una query condivisa da intestazione e barra di stato) e conteggio di quelle finite
// da quando si è aperto il pannello l'ultima volta.
import { useQuery } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"

import { type TaskOut, TasksService } from "@/client"
import { TASK_STARTED } from "@/lib/waitTask"

export const isRunning = (s: string) => s === "queued" || s === "running"

export function useActiveTasks() {
  const query = useQuery({
    queryKey: ["tasks-active"],
    queryFn: () => TasksService.activeTasks().then((r) => r.data),
    // veloce solo mentre qualcosa lavora; altrimenti un controllo ogni tanto
    refetchInterval: (q) =>
      (q.state.data ?? []).some((t) => isRunning(t.status)) ? 1500 : 30000,
    meta: { errorToast: false }, // la barra di stato non deve far scattare avvisi
  })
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
    seen.current = now
  }, [data])
  return { list, running, finished, clearFinished: () => setFinished(0) }
}
