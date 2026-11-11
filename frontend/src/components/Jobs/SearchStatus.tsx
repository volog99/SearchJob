// «Ricerca in corso» (grafica 2026-11-10 §6): scheda sempre visibile in cima agli annunci con le fasi, la
// percentuale e i conteggi che crescono mentre arrivano gli annunci.
import type { SearchRun } from "@/client"
import CountUp from "@/components/Common/CountUp"
import TaskProgress, { type TaskState } from "@/components/Tasks/TaskProgress"

const COUNTS: [keyof SearchRun, string][] = [
  ["collected", "raccolti"],
  ["new", "nuovi"],
  ["scored", "valutati"],
]

export default function SearchStatus({
  task,
  run,
}: {
  task: TaskState | null
  run?: SearchRun | null
}) {
  const live = run?.status === "in_corso" ? run : null
  return (
    <section
      data-testid="ricerca-in-corso"
      aria-live="polite"
      className="flex flex-col gap-3 rounded-[10px] border border-primary/40 bg-card p-4 animate-fade-in"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-[15px] font-semibold leading-5">
          Ricerca in corso
        </h2>
        {live && (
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
      <TaskProgress task={task} label="Ricerca" />
    </section>
  )
}
