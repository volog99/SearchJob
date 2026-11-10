// Barra di avanzamento unica per ogni attesa (spec Fase 9 §5b): percentuale, fase attuale e fasi fatte.
import { Check } from "lucide-react"

import { Progress } from "@/components/ui/progress"

export type TaskStep = { at?: string; progress?: number; detail?: string }
export type TaskState = {
  progress?: number | null
  detail?: string | null
  steps?: TaskStep[] | null
}

export default function TaskProgress({
  task,
  label,
}: {
  task?: TaskState | null
  label: string
}) {
  const value = task?.progress ?? 0
  const done = (task?.steps ?? []).slice(0, -1)
  return (
    <div className="flex flex-col gap-1.5" data-testid="avanzamento">
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="font-medium">
          {task?.detail || `${label}: avvio…`}
        </span>
        <span className="tabular-nums text-muted-foreground">{value}%</span>
      </div>
      <Progress value={value} aria-label={`${label}: ${value}%`} />
      {done.length > 0 && (
        <ol className="flex flex-col gap-0.5 text-xs text-muted-foreground">
          {done.map((s, i) => (
            <li key={`${s.at}-${i}`} className="flex items-center gap-1">
              <Check className="size-3" aria-hidden />
              {s.detail}
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
