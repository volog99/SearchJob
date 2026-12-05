// Una riga del monitor: esito con icona e parola, secondi che scorrono, dettaglio tecnico al clic.
import {
  Check,
  Dot,
  LoaderCircle,
  type LucideIcon,
  TriangleAlert,
  X,
} from "lucide-react"
import { useState } from "react"

import { cn } from "@/lib/utils"
import { isRunning, type Row, type Status, statusOf } from "./model"
import { details, formatSeconds, phrase, type RoleLabels } from "./phrases"

const LOOK: Record<Status["kind"], [LucideIcon, string]> = {
  running: [LoaderCircle, "text-info"],
  ok: [Check, "text-success"],
  warn: [TriangleAlert, "text-warning"],
  error: [X, "text-destructive"],
}

export function StatusMark({ status }: { status: Status | null }) {
  const [Icon, tone] = status
    ? LOOK[status.kind]
    : [Dot, "text-muted-foreground"]
  return (
    <span className={cn("inline-flex shrink-0 items-center gap-1", tone)}>
      <Icon
        aria-hidden
        className={cn(
          "size-3.5",
          status?.kind === "running" && "motion-safe:animate-spin",
        )}
      />
      {status && <span className="text-xs">{status.word}</span>}
    </span>
  )
}

/** Secondi trascorsi di una riga ancora in corso, altrimenti `null`. */
export function elapsed(row: Row, now: number): string | null {
  if (!isRunning(row)) return null
  return formatSeconds(
    Math.max(0, Math.floor((now - Date.parse(row.at)) / 1000)),
  )
}

export default function EventRow({
  row,
  now,
  roles,
}: {
  row: Row
  now: number
  roles: RoleLabels
}) {
  const [open, setOpen] = useState(false)
  const more = details(row.event)
  const time = elapsed(row, now)
  const text = [phrase(row.event, roles), time].filter(Boolean).join(" · ")
  const line = (
    <>
      <StatusMark status={statusOf(row.event)} />
      <span className="min-w-0 break-words">{text}</span>
    </>
  )
  return (
    <li data-testid="monitor-riga" className="py-0.5">
      {more.length > 0 ? (
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
          className="flex w-full items-start gap-2 text-left hover:bg-muted"
        >
          {line}
        </button>
      ) : (
        <div className="flex items-start gap-2">{line}</div>
      )}
      {open && (
        <ul className="pl-5 font-mono text-xs text-muted-foreground">
          {more.map((d) => (
            <li key={d}>{d}</li>
          ))}
        </ul>
      )}
    </li>
  )
}
