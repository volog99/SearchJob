// Saldo del riquadro «Chiavi API» della Dashboard: del servizio, stimato o sconosciuto («—»).
import type { KeyBalance } from "@/client"
import { amount, exactNumber } from "../Settings/keysFormat" // relativo: lo legge anche `bun test`

export const UNKNOWN = "—"

export function dashboardBalance(b?: KeyBalance | null): {
  text: string
  estimated?: boolean
  warn?: boolean
} {
  if (!b || b.value == null) {
    if (b?.source === "gratis") return { text: "gratis" }
    return { text: UNKNOWN }
  }
  if (b.source === "stima")
    return {
      text: amount(b.value, "EUR"),
      estimated: true,
      warn: Boolean(b.low || b.below_zero),
    }
  const text =
    b.limit != null && b.unit && b.unit !== "EUR" && b.unit !== "USD"
      ? `${exactNumber(Math.round(b.value))} / ${exactNumber(Math.round(b.limit))} ${b.unit}`
      : amount(b.value, b.unit)
  return { text, warn: Boolean(b.low) }
}
