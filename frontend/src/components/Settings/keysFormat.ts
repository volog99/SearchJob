// Formati delle Chiavi API (spec Selezione rapida §6.5): numeri abbreviati in italiano e saldo.
import type { KeyOut } from "@/client"

const exact = new Intl.NumberFormat("it-IT")
const oneDecimal = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 1 })
const money = new Intl.NumberFormat("it-IT", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

/** «860», «8,6 k», «86 k», «1,2 M»: il numero esatto va nel tooltip (`exactNumber`). */
export function abbrev(value: number): string {
  const abs = Math.abs(value)
  if (abs < 1000) return exact.format(value)
  if (Math.round(abs / 1000) < 1000) {
    const k = value / 1000
    return `${Math.abs(k) < 10 ? oneDecimal.format(k) : exact.format(Math.round(k))} k`
  }
  const m = value / 1_000_000
  return `${Math.abs(m) < 10 ? oneDecimal.format(m) : exact.format(Math.round(m))} M`
}

export const exactNumber = (value: number) => exact.format(value)

const SYMBOLS: Record<string, string> = { EUR: "€", USD: "$" }

export function amount(value: number, unit?: string | null): string {
  if (!unit || SYMBOLS[unit])
    return `${money.format(value)} ${SYMBOLS[unit ?? "EUR"]}`
  return `${exact.format(Math.round(value))} ${unit}`
}

/** Testo del saldo accanto al nome; `null` = niente da mostrare (servizi senza saldo). */
export function balanceText(key: KeyOut): {
  text: string
  missing?: boolean
  warn?: boolean
} | null {
  const b = key.balance
  if (b.source === "gratis") return { text: "gratis" }
  if (b.source === "servizio" && b.value != null) {
    const money = !b.unit || SYMBOLS[b.unit]
    const text =
      b.limit != null && !money
        ? `Saldo: ${exact.format(Math.round(b.value))} / ${exact.format(Math.round(b.limit))} ${b.unit}`
        : `Saldo: ${amount(b.value, b.unit)}`
    return { text, warn: b.low }
  }
  if (b.source === "stima" && b.value != null) {
    if (b.below_zero)
      return {
        text: "≈ 0,00 € (stima) · controlla nella console",
        warn: true,
      }
    return { text: `≈ ${amount(b.value, "EUR")} (stima)`, warn: b.low }
  }
  if (key.kind === "ai" && !key.local)
    return { text: "Saldo: inserisci il credito caricato", missing: true }
  return null
}

/** Unità della soglia d'avviso: la stessa del saldo (OpenRouter in dollari, stima in euro). */
export function alertUnit(key: KeyOut): string {
  const unit = key.balance.unit
  if (key.balance.source === "servizio" && unit) return SYMBOLS[unit] ?? unit
  return key.kind === "ai" ? "€" : "crediti"
}

/** Chiamate a modelli senza prezzo nel catalogo: la spesa stimata non le conta. */
export function unpricedText(key: KeyOut): string | null {
  const n = key.usage.month.unpriced_calls ?? 0
  if (!n) return null
  return `${exact.format(n)} ${n === 1 ? "chiamata" : "chiamate"} senza prezzo: stima incompleta`
}

const date = new Intl.DateTimeFormat("it-IT", {
  day: "numeric",
  month: "long",
  year: "numeric",
})

export const formatDate = (iso?: string | null) =>
  iso ? date.format(new Date(iso)) : ""

/** Il server manda il codice del gruppo (ai, annunci, aziende): qui diventa il titolo. */
const KEY_GROUPS = [
  { id: "ai", title: "Provider AI" },
  { id: "annunci", title: "Annunci e ricerca web" },
  { id: "aziende", title: "Aziende e reputazione" },
] as const
const OTHER_GROUP = { id: "altro", title: "Altre chiavi" }

/** Gruppi non vuoti, nell'ordine fisso; un codice sconosciuto finisce in «Altre chiavi», mai nascosto. */
export function groupKeys(
  keys: KeyOut[],
): { id: string; title: string; rows: KeyOut[] }[] {
  const known = new Set<string>(KEY_GROUPS.map((g) => g.id))
  return [...KEY_GROUPS, OTHER_GROUP]
    .map((g) => ({
      ...g,
      rows: keys.filter((k) =>
        g === OTHER_GROUP ? !known.has(k.group) : k.group === g.id,
      ),
    }))
    .filter((g) => g.rows.length > 0)
}
