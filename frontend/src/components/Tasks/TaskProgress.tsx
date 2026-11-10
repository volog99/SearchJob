// Avanzamento di un'attività (spec 2026-11-10 §4): fase attuale con percentuale in mono, barra, fasi fatte come
// elenco con spunte (Phases). Le prop non cambiano nome: `task` e `label`.
import Phases, { type Phase } from "@/components/Common/Phases"
import { Progress } from "@/components/ui/progress"

export type TaskStep = { at?: string; progress?: number; detail?: string }
export type TaskState = {
  status?: string
  progress?: number | null
  detail?: string | null
  steps?: TaskStep[] | null
}

/** Le fasi del task: quelle registrate sono fatte, l'ultima (se è il dettaglio attuale) è in corso. */
export function taskPhases(task?: TaskState | null): Phase[] {
  const steps = (task?.steps ?? []).filter((s) => s.detail)
  const done = task?.status === "done"
  return steps.map((s, i) => ({
    label: s.detail,
    state:
      !done && i === steps.length - 1 && s.detail === task?.detail
        ? "running"
        : "done",
  }))
}

export default function TaskProgress({
  task,
  label,
}: {
  task?: TaskState | null
  label: string
}) {
  const value = task?.progress ?? 0
  const phases = taskPhases(task)
  return (
    <div className="flex flex-col gap-2" data-testid="avanzamento">
      <Progress
        value={value}
        label={task?.detail || `${label}: avvio…`}
        aria-label={`${label}: ${value}%`}
      />
      {phases.length > 0 && <Phases items={phases} className="text-xs" />}
    </div>
  )
}
