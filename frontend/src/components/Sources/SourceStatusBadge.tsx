// Stato di una fonte come badge (grafica 2026-11-10 §6, linguetta «Fonti»): testo in italiano, tono fisso.
import { Badge, type BadgeTone } from "@/components/ui/badge"

const STATUS: Record<string, [string, BadgeTone]> = {
  attiva: ["Attiva", "success"],
  disattiva: ["Spenta", "neutral"],
  errore: ["Errore", "warning"],
  da_aggiornare: ["Da reimparare", "warning"],
  da_configurare: ["Da configurare", "warning"],
  in_attesa_chiave: ["Serve la chiave", "warning"],
  proposta: ["Proposta", "info"],
}

export default function SourceStatusBadge({
  status,
}: {
  status: string | null | undefined
}) {
  const [label, tone] = STATUS[status ?? ""] ?? [
    status || "Senza stato",
    "neutral",
  ]
  return (
    <Badge tone={tone} data-source-status={status ?? ""}>
      {label}
    </Badge>
  )
}
