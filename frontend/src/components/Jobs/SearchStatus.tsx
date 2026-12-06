// «Ricerca in corso»: una riga compatta in cima agli annunci (titolo, fase, conteggi che crescono, barra sottile e i
// comandi «Ferma la ricerca» e «Rimanda di un'ora», F15) che lascia lo spazio alla lista. Le fasi e le fonti lette una
// per una (F16) stanno nella finestra «Dettagli della ricerca» (SearchDetails.tsx), come nel prototipo.
// Rimandata: dice a che ora parte e offre «Parti ora».
import type { SearchRun } from "@/client"
import CountUp from "@/components/Common/CountUp"
import type { TaskState } from "@/components/Tasks/TaskProgress"
import { Button } from "@/components/ui/button"
import { Progress, Ring } from "@/components/ui/progress"
import { serverDate } from "@/lib/dates"
import { isPostponed } from "./useSearchRun"

export const COUNTS: [keyof SearchRun, string][] = [
  ["collected", "raccolti"],
  ["new", "nuovi"],
  ["scored", "valutati"],
]

export type Controls = {
  profileId: string
  onStop: () => void
  onPostpone: () => void
  onRunNow: () => void
  busy?: boolean
}

export type RunState = TaskState & { run_after?: string | null }

/** A che ora parte una ricerca rimandata («10:45»), vuoto se non lo è. */
export function postponedAt(task: RunState | null): string {
  if (!isPostponed(task ?? undefined)) return ""
  return serverDate(task?.run_after ?? "").toLocaleTimeString("it-IT", {
    timeZone: "Europe/Rome",
    hour: "2-digit",
    minute: "2-digit",
  })
}

export function Counts({ run }: { run: SearchRun }) {
  return (
    <p className="flex gap-3 text-[13px] text-muted-foreground">
      {COUNTS.map(([key, label]) => (
        <span key={key}>
          <CountUp
            value={Number(run[key] ?? 0)}
            className="font-mono text-foreground tabular-nums"
          />{" "}
          {label}
        </span>
      ))}
    </p>
  )
}

/** «Rimanda di un'ora» / «Parti ora» e «Ferma la ricerca» / «Annulla la ricerca». */
export function SearchControls({
  controls,
  postponed,
  size = "sm",
}: {
  controls: Controls
  postponed: boolean
  size?: "sm" | "default"
}) {
  return (
    <>
      {postponed ? (
        <Button
          size={size}
          variant="secondary"
          disabled={controls.busy}
          onClick={controls.onRunNow}
        >
          Parti ora
        </Button>
      ) : (
        <Button
          size={size}
          variant="ghost"
          disabled={controls.busy}
          onClick={controls.onPostpone}
        >
          Rimanda di un'ora
        </Button>
      )}
      <Button
        size={size}
        variant="ghost"
        disabled={controls.busy}
        onClick={controls.onStop}
      >
        {postponed ? "Annulla la ricerca" : "Ferma la ricerca"}
      </Button>
    </>
  )
}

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
  const at = postponedAt(task)
  const value = task?.progress ?? 0
  const phase = task?.detail || "avvio…"
  return (
    <section
      data-testid="ricerca-in-corso"
      aria-live="polite"
      className="relative flex flex-wrap items-center gap-x-3 gap-y-1 overflow-hidden rounded-[10px] border border-primary/40 bg-card py-1 pr-2 pl-3 animate-fade-in"
    >
      <h2 className="flex items-center gap-2 text-sm leading-5 font-semibold">
        {!postponed && (
          <Ring
            size={16}
            value={task?.progress ?? undefined}
            aria-hidden="true"
          />
        )}
        {postponed ? "Ricerca rimandata" : "Ricerca in corso"}
      </h2>
      {postponed ? (
        <p className="text-[13px] text-muted-foreground">
          Parte alle <span className="font-mono text-foreground">{at}</span>.
        </p>
      ) : (
        <span className="min-w-0 flex-1 truncate text-[13px] text-foreground-secondary">
          {phase}
        </span>
      )}
      {live && !postponed && <Counts run={live} />}
      {controls && (
        <span className="ml-auto flex gap-1">
          <SearchControls controls={controls} postponed={postponed} />
        </span>
      )}
      {!postponed && (
        <Progress
          value={value}
          aria-label={`Ricerca: ${value}%`}
          className="absolute inset-x-0 bottom-0 gap-0"
        />
      )}
    </section>
  )
}
