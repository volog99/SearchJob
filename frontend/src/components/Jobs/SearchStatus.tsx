// «Ricerca in corso» (grafica 2026-11-10 §6): scheda sempre visibile in cima agli annunci con le fasi, la
// percentuale e i conteggi che crescono mentre arrivano gli annunci; le fonti lette una per una (F16) e i comandi
// «Ferma la ricerca» e «Rimanda di un'ora» (F15). Rimandata: dice a che ora parte e offre «Parti ora».
import type { SearchRun } from "@/client"
import CountUp from "@/components/Common/CountUp"
import TaskProgress, { type TaskState } from "@/components/Tasks/TaskProgress"
import { Button } from "@/components/ui/button"
import { serverDate } from "@/lib/dates"
import SearchEvents from "./NewSearch/SearchEvents"
import { isPostponed } from "./useSearchRun"

const COUNTS: [keyof SearchRun, string][] = [
  ["collected", "raccolti"],
  ["new", "nuovi"],
  ["scored", "valutati"],
]

type Controls = {
  profileId: string
  onStop: () => void
  onPostpone: () => void
  onRunNow: () => void
  busy?: boolean
}

type RunState = TaskState & { run_after?: string | null }

export default function SearchStatus({
  task,
  run,
  controls,
}: {
  task: RunState | null
  run?: SearchRun | null
  controls?: Controls
}) {
  const live = run?.status === "in_corso" ? run : null
  const postponed = isPostponed(task ?? undefined)
  const at = postponed
    ? serverDate(task?.run_after ?? "").toLocaleTimeString("it-IT", {
        timeZone: "Europe/Rome",
        hour: "2-digit",
        minute: "2-digit",
      })
    : ""
  return (
    <section
      data-testid="ricerca-in-corso"
      aria-live="polite"
      className="flex flex-col gap-3 rounded-[10px] border border-primary/40 bg-card p-4 animate-fade-in"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-[15px] font-semibold leading-5">
          {postponed ? "Ricerca rimandata" : "Ricerca in corso"}
        </h2>
        {live && !postponed && (
          <p className="flex gap-3 text-[13px] text-muted-foreground">
            {COUNTS.map(([key, label]) => (
              <span key={key}>
                <CountUp
                  value={Number(live[key] ?? 0)}
                  className="font-mono text-foreground tabular-nums"
                />{" "}
                {label}
              </span>
            ))}
          </p>
        )}
      </div>
      {postponed ? (
        <p className="text-sm text-muted-foreground">
          Parte alle <span className="font-mono text-foreground">{at}</span>.
        </p>
      ) : (
        <>
          <TaskProgress task={task} label="Ricerca" />
          {controls && <SearchEvents profileId={controls.profileId} />}
        </>
      )}
      {controls && (
        <div className="flex flex-wrap gap-2">
          {postponed ? (
            <Button
              size="sm"
              variant="secondary"
              disabled={controls.busy}
              onClick={controls.onRunNow}
            >
              Parti ora
            </Button>
          ) : (
            <Button
              size="sm"
              variant="ghost"
              disabled={controls.busy}
              onClick={controls.onPostpone}
            >
              Rimanda di un'ora
            </Button>
          )}
          <Button
            size="sm"
            variant="ghost"
            disabled={controls.busy}
            onClick={controls.onStop}
          >
            {postponed ? "Annulla la ricerca" : "Ferma la ricerca"}
          </Button>
        </div>
      )}
    </section>
  )
}
