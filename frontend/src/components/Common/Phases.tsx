// Elenco di fasi (spec 2026-11-10 §3): fatta, in corso, da fare, errore; il dettaglio sta a destra in 13 px.
import { Check, Circle, Loader2, X } from "lucide-react"
import type { ReactNode } from "react"

import { cn } from "@/lib/utils"

export type PhaseState = "done" | "running" | "pending" | "error"

export type Phase = {
  label: ReactNode
  state: PhaseState
  /** Esito o costo; i numeri vanno in mono. */
  detail?: ReactNode
}

function Icon({ state }: { state: PhaseState }) {
  const cls = "size-4 shrink-0"
  switch (state) {
    case "done":
      return (
        <Check
          className={cn(cls, "text-success animate-check-pop")}
          aria-hidden="true"
        />
      )
    case "running":
      return (
        <Loader2
          className={cn(cls, "text-primary animate-spin")}
          aria-hidden="true"
        />
      )
    case "error":
      return <X className={cn(cls, "text-destructive")} aria-hidden="true" />
    default:
      return (
        <Circle
          className={cn(cls, "text-muted-foreground")}
          aria-hidden="true"
        />
      )
  }
}

export default function Phases({
  items,
  className,
}: {
  items: Phase[]
  className?: string
}) {
  return (
    <ol data-slot="phases" className={cn("flex flex-col gap-2", className)}>
      {items.map((item, i) => (
        <li
          key={i}
          data-state={item.state}
          aria-current={item.state === "running" ? "step" : undefined}
          className={cn(
            "flex items-center gap-2 text-sm",
            item.state === "pending" && "text-muted-foreground",
            item.state === "error" && "text-destructive",
          )}
        >
          <Icon state={item.state} />
          <span className="min-w-0 flex-1 truncate">{item.label}</span>
          {item.detail != null && (
            <span className="text-muted-foreground shrink-0 font-mono text-[13px] tabular-nums">
              {item.detail}
            </span>
          )}
        </li>
      ))}
    </ol>
  )
}
