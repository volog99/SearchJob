// Modulo di modifica delle offerte: rilegge i valori salvati (contratto, welfare e benefit).
import { typedNumber } from "@/components/Settings/numberInput"

export type Benefit = { nome: string; valore_mese?: number | null }

const same = (a: string, b: string) =>
  a.trim().toLowerCase() === b.trim().toLowerCase()

/** «tempo indeterminato» dall'annuncio = «Tempo indeterminato» dell'elenco; altrimenti resta com'è. */
export const presetValue = (value: string, options: string[]) =>
  options.find((o) => value && same(o, value)) ?? value

/** Stesso valore a meno di maiuscole e spazi: non conta come correzione a mano. */
export const sameText = (a: unknown, b: unknown) =>
  typeof a === "string" && typeof b === "string" ? same(a, b) : a === b

const num = new Intl.NumberFormat("it-IT", {
  maximumFractionDigits: 2,
  useGrouping: false,
})

/** Una riga per benefit: «Buoni pasto: 8», «Mensa». */
export const benefitsText = (list: Benefit[]) =>
  list
    .filter((b) => b && typeof b.nome === "string")
    .map((b) =>
      typeof b.valore_mese === "number"
        ? `${b.nome}: ${num.format(b.valore_mese)}`
        : b.nome,
    )
    .join("\n")

const LINE =
  /^(.*?)[\s:]*(\d+(?:[.,]\d+)?)\s*(?:€|euro)?(?:\s*\/\s*mese|\s+al\s+mese)?$/i

/** Il testo del modulo torna una lista: righe vuote saltate, valore in €/mese facoltativo. */
export function parseBenefits(text: string): Benefit[] {
  return text
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean)
    .map((line) => {
      const m = LINE.exec(line)
      const value = m ? typedNumber(m[2], null) : null
      if (m?.[1].trim() && value != null)
        return { nome: m[1].trim().slice(0, 80), valore_mese: value }
      return { nome: line.slice(0, 80) }
    })
}
