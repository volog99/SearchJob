// Stato della ricerca annunci condiviso tra il pulsante accanto al titolo e il riepilogo (spec Fase 9 §6).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { JobsService, type Task, TasksService } from "@/client"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { waitTask } from "@/lib/waitTask"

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
  })
  const start = useMutation({
    mutationFn: async () => {
      const res = await JobsService.startSearch({
        path: { profile_id: profileId },
      })
      setTask(res.data)
      await waitTask(res.data.id ?? "", {
        tries: 600,
        label: "La ricerca",
        onProgress: setTask,
      })
    },
    onError: (e: Error) => showErrorToast(e.message),
    onSettled: () => {
      setTask(null)
      for (const key of ["search-last", "jobs", "sources"])
        queryClient.invalidateQueries({ queryKey: [key, profileId] })
    },
  })
  const background = (active.data ?? []).find(
    (t) =>
      t.kind === "search.run" &&
      (t.status === "queued" || t.status === "running"),
  )
  const running =
    start.isPending || last.data?.status === "in_corso" || Boolean(background)
  return { start, task: task ?? background ?? null, running, last: last.data }
}
