import type { SearchRun } from "@/client"
import CompletenessWarning from "@/components/Profile/CompletenessWarning"
import TaskProgress, { type TaskState } from "@/components/Tasks/TaskProgress"
import { Card, CardContent } from "@/components/ui/card"
import { isFinishedRun } from "./searchRun"

export default function SearchSummary({
  profileId,
  running,
  task,
  run,
}: {
  profileId: string
  running: boolean
  task: TaskState | null
  run?: SearchRun | null
}) {
  return (
    <Card>
      <CardContent className="flex flex-col gap-3 p-5">
        <CompletenessWarning profileId={profileId} purpose="search" />
        {running ? (
          <TaskProgress task={task} label="Ricerca" />
        ) : (
          <span className="text-sm text-muted-foreground">
            La ricerca parte anche da sola una volta al giorno.
          </span>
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
