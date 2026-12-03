import type { ObligationDue } from "@/client"
import { formatDate } from "@/lib/dates"

/** Riquadro «Prossima scadenza»: la prima non ancora fatta, con la data in mono. */
export default function NextDue({ rows }: { rows: ObligationDue[] }) {
  const next = rows
    .filter((d) => d.state !== "fatto")
    .sort((a, b) => a.due_on.localeCompare(b.due_on))[0]
  if (!next) return null
  return (
    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 rounded-[10px] border border-border-strong bg-surface-2 px-4 py-3">
      <span className="text-[12px] font-medium tracking-wide text-muted-foreground uppercase">
        Prossima scadenza
      </span>
      <span className="font-mono text-lg tabular-nums">
        {formatDate(next.due_on)}
      </span>
      <span className="text-sm">{next.title}</span>
      {next.where && (
        <span className="text-[13px] text-muted-foreground">{next.where}</span>
      )}
    </div>
  )
}
