import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Search } from "lucide-react"
import { useState } from "react"

import { JobsService, type Task } from "@/client"
import CompletenessWarning from "@/components/Profile/CompletenessWarning"
import TaskProgress, { type TaskState } from "@/components/Tasks/TaskProgress"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"
import { waitTask } from "@/lib/waitTask"
import { isFinishedRun } from "./searchRun"

export default function SearchSummary({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const [task, setTask] = useState<Task | null>(null)
  const last = useQuery({
    queryKey: ["search-last", profileId],
    queryFn: () =>
      JobsService.lastSearch({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    refetchInterval: (q) =>
      q.state.data?.status === "in_corso" ? 2000 : false,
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
  const run = last.data
  const running = start.isPending || run?.status === "in_corso"
  return (
    <Card>
      <CardContent className="flex flex-col gap-3 p-5">
        <CompletenessWarning profileId={profileId} purpose="search" />
        <div className="flex flex-wrap items-center gap-3">
          <Button onClick={() => start.mutate()} disabled={running}>
            <Search className="size-4" />
            {running ? "Ricerca in corso…" : "Avvia ricerca"}
          </Button>
          <span className="text-sm text-muted-foreground">
            La ricerca parte anche da sola una volta al giorno.
          </span>
        </div>
        {start.isPending && (
          <TaskProgress task={task as TaskState | null} label="Ricerca" />
        )}
        {run && isFinishedRun(run) && (
          <div data-testid="riepilogo-ricerca" className="text-sm">
            <p>
              Ultima ricerca: {run.collected} raccolti → {run.new} nuovi →{" "}
              {run.excluded} esclusi → {run.scored} valutati →{" "}
              <b>{run.above_threshold} sopra soglia</b>
            </p>
            {(run.errors ?? []).map((e) => (
              <p key={e} className="text-amber-700">
                △ {e}
              </p>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
