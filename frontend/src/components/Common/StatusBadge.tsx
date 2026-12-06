// Badge di stato di una candidatura (spec 2026-11-10 §3): colori fissi per stato, testo in italiano.
import { STATUS } from "@/components/Applications/eventLog"
import { Badge, type BadgeTone } from "@/components/ui/badge"
import { cn } from "@/lib/utils"

const TONE: Record<string, BadgeTone> = {
  preparazione: "neutral",
  in_compilazione: "neutral",
  pronta: "neutral",
  inviata: "info",
  risposta: "info",
  colloquio: "primary",
  offerta: "success",
  rifiutata: "neutral",
  ritirata: "neutral",
  serve_intervento: "warning",
}

const CLOSED = new Set(["rifiutata", "ritirata"])

export default function StatusBadge({
  status,
  selfReported = false,
  className,
}: {
  status: string | null | undefined
  /** Candidatura fatta fuori e segnata dall'utente (C23): «Inviata (segnata da te)». */
  selfReported?: boolean
  className?: string
}) {
  const key = status ?? ""
  return (
    <Badge
      tone={TONE[key] ?? "neutral"}
      data-status={key}
      className={cn(CLOSED.has(key) && "line-through", className)}
    >
      {key ? (STATUS[key] ?? key) : "Senza stato"}
      {selfReported && key === "inviata" && " (segnata da te)"}
    </Badge>
  )
}
