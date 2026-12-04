// Tetto delle pagine lette con il modello locale a ogni giro (`jobs.limits.local_pages_per_run`, API 0–200).
import { parseNumberInput, rangeError } from "@/components/Settings/numberInput"

export const LOCAL_PAGES_MAX = 200

/** Testo del campo → valore da salvare; vuoto = nessun cambiamento (resta il valore di prima). */
export function localPagesValue(
  text: string,
): { value: number | null } | { error: string } {
  const parsed = parseNumberInput(text)
  if ("error" in parsed) return parsed
  if (parsed.value != null && !Number.isInteger(parsed.value))
    return { error: "Scrivi un numero intero" }
  const outside = rangeError(parsed.value, 0, LOCAL_PAGES_MAX)
  return outside ? { error: outside } : parsed
}
