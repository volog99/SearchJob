// Stato della ricerca annunci condiviso tra il pulsante accanto al titolo e il riepilogo (spec Fase 9 §6), più
// «Ferma» e «Rimanda di un'ora» con Annulla (F15) e la ricerca di una ricerca salvata (F12, «Ripeti»).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { toast } from "sonner"

import {
  JobsService,
  SavedSearchesService,
  type Task,
  TasksService,
} from "@/client"
import useCustomToast from "@/hooks/useCustomToast"
import { serverDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { waitTask } from "@/lib/waitTask"

/** In coda e con la partenza tra più di un minuto: «rimandata» (F15). */
export function isPostponed(t?: {
  status?: string
  run_after?: string | null
}): boolean {
  if (t?.status !== "queued" || !t.run_after) return false
  return serverDate(t.run_after).getTime() > Date.now() + 60_000
}

export default function useSearchRun(profileId: string) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const [task, setTask] = useState<Task | null>(null)
  const last = useQuery({
    queryKey: [K.searchLast, profileId],
    queryFn: () =>
      JobsService.lastSearch({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(profileId),
    refetchInterval: (q) =>
      q.state.data?.status === "in_corso" ? 2000 : false,
  })
  // stessa query del pannello «Attività»: la barra c'è anche per la ricerca partita da sola
  const active = useQuery({
    queryKey: [K.tasksActive],
    queryFn: () => TasksService.activeTasks().then((r) => r.data),
    refetchInterval: (q) =>
      (q.state.data ?? []).some(
        (t) =>
          t.kind === "search.run" &&
          (t.status === "queued" || t.status === "running"),
      )
        ? 3000
        : false,
  })
  const refreshAll = () => {
    for (const key of ["search-last", "jobs", "sources", "saved-searches"])
      queryClient.invalidateQueries({ queryKey: [key, profileId] })
    queryClient.invalidateQueries({ queryKey: [K.tasksActive] })
  }
  /** Avvia la ricerca di sempre, o quella di una ricerca salvata (`savedId`), e ne segue l'avanzamento. */
  const start = useMutation({
    mutationFn: async (savedId?: string) => {
      const res = savedId
        ? await SavedSearchesService.searchesRunSaved({
            path: { profile_id: profileId, search_id: savedId },
          })
        : await JobsService.startSearch({ path: { profile_id: profileId } })
      setTask(res.data)
      await waitTask(res.data.id ?? "", {
        tries: 600,
        label: "La ricerca",
        onProgress: setTask,
        // rimandata: non si resta ad aspettarla, la barra la segue dall'elenco delle attività
        stopWhen: (t) => isPostponed(t),
      })
    },
    onError: (e: Error) => showErrorToast(e.message),
    onSettled: () => {
      setTask(null)
      refreshAll()
    },
  })
  // la ricerca di un altro profilo non è la nostra: si guarda il profilo nell'attività (se c'è)
  const background = (active.data ?? []).find((t) => {
    const owner = (t as { profile_id?: string | null }).profile_id
    return (
      t.kind === "search.run" &&
      (t.status === "queued" || t.status === "running") &&
      (!owner || owner === profileId)
    )
  })
  const current = task ?? background ?? null
  const taskId = current?.id
  const running =
    start.isPending || last.data?.status === "in_corso" || Boolean(background)

  /** «Parti ora»: toglie il rinvio (e serve anche all'Annulla di «Rimanda»). */
  const runNow = useMutation({
    mutationFn: (id: string) =>
      TasksService.runNow({ path: { task_id: id } }).then((r) => r.data),
    onError: (e: Error) => showErrorToast(e.message),
    onSettled: refreshAll,
  })
  const stop = useMutation({
    mutationFn: (id: string) =>
      TasksService.stopTask({ path: { task_id: id } }).then((r) => r.data),
    onSuccess: () =>
      toast("Ricerca fermata: tengo gli annunci già raccolti e valutati."),
    onError: (e: Error) => showErrorToast(e.message),
    onSettled: refreshAll,
  })
  const postpone = useMutation({
    mutationFn: (id: string) =>
      TasksService.postponeTask({ path: { task_id: id } }).then((r) => r.data),
    onSuccess: (queued) =>
      toast("Ricerca rimandata di un'ora", {
        action: {
          label: "Annulla",
          onClick: () => runNow.mutate(queued.id ?? ""),
        },
      }),
    onError: (e: Error) => showErrorToast(e.message),
    onSettled: refreshAll,
  })
  // dall'attività in coda (elenco) o da quella appena avviata (con il suo carico)
  const currentSavedId =
    (current as { saved_search_id?: string | null } | null)?.saved_search_id ??
    (current as { payload?: { saved_search_id?: string } } | null)?.payload
      ?.saved_search_id
  const runningSavedId = running
    ? (currentSavedId ??
      (last.data?.status === "in_corso" ? last.data.saved_search_id : null) ??
      null)
    : null
  return {
    runningSavedId,
    start,
    stop,
    postpone,
    runNow,
    taskId,
    task: current,
    running,
    last: last.data,
  }
}
