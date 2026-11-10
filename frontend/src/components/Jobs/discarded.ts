// Annunci scartati: etichette dei motivi, riga «Scartato: <motivo> · <quando>» e filtro.
import { serverDate } from "@/lib/dates"

export const REASON_LABELS: Record<string, string> = {
  "troppo lontano": "Troppo lontano",
  stipendio: "Stipendio",
  ruolo: "Ruolo",
  azienda: "Azienda",
  altro: "Altro",
}

const ROME = "Europe/Rome"
const dayKey = (d: Date) => d.toLocaleDateString("sv-SE", { timeZone: ROME })

function when(at: string | null | undefined, now: Date): string | null {
  const date = at ? serverDate(at) : null
  if (!date || Number.isNaN(date.getTime())) return null
  if (dayKey(date) === dayKey(now)) return "oggi"
  if (dayKey(date) === dayKey(new Date(now.getTime() - 86_400_000)))
    return "ieri"
  return date.toLocaleDateString("it-IT", {
    timeZone: ROME,
    day: "numeric",
    month: "long",
    year: "numeric",
  })
}

export function discardedLine(
  reason: string | null | undefined,
  at: string | null | undefined,
  now: Date = new Date(),
): string {
  const label = reason ? `: ${REASON_LABELS[reason] ?? reason}` : ""
  const day = when(at, now)
  return `Scartato${label}${day ? ` · ${day}` : ""}`
}

type WithStatus = { match?: { status?: string | null } | null }

/** Divide gli annunci: in «Scartati» si vedono solo gli scartati, altrove solo gli altri. */
export function splitDiscarded<T extends WithStatus>(
  items: T[],
  onlyDiscarded: boolean,
): { shown: T[]; discarded: T[] } {
  const discarded = items.filter((j) => j.match?.status === "scartato")
  const rest = items.filter((j) => j.match?.status !== "scartato")
  return { shown: onlyDiscarded ? discarded : rest, discarded }
}
