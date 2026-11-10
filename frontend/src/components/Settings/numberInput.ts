// Numeri scritti a mano nelle Impostazioni: formato italiano (1.234,56) o semplice (12.5).
// Un numero non valido non si salva mai (prima diventava NaN → null e cancellava il valore).

export const NUMBER_ERROR =
  "Numero non valido: usa solo cifre, con la virgola per i decimali (es. 1.234,56)"

export type ParsedNumber = { value: number | null } | { error: string }

export function parseNumberInput(text: string): ParsedNumber {
  const raw = text.trim()
  if (raw === "") return { value: null }
  let plain: string
  if (raw.includes(",")) {
    // virgola = decimali; i punti prima sono solo separatori delle migliaia
    if (!/^\d{1,3}(\.\d{3})*,\d+$|^\d+,\d+$/.test(raw))
      return { error: NUMBER_ERROR }
    plain = raw.replace(/\./g, "").replace(",", ".")
  } else if (/^\d{1,3}(\.\d{3})+$/.test(raw)) {
    plain = raw.replace(/\./g, "") // 1.500 = millecinquecento
  } else if (/^\d+(\.\d+)?$/.test(raw)) {
    plain = raw
  } else return { error: NUMBER_ERROR }
  return { value: Number(plain) }
}

/** Limiti del campo: un valore fuori dai limiti non si salva e il messaggio compare vicino al campo. */
export function rangeError(
  value: number | null,
  min: number | undefined,
  max: number | undefined,
): string | null {
  if (value == null) return null // vuoto = predefinito
  if (min != null && value < min)
    return `Il valore minimo è ${String(min).replace(".", ",")}`
  if (max != null && value > max)
    return `Il valore massimo è ${String(max).replace(".", ",")}`
  return null
}

/** Coppia minimo–massimo (es. stipendio): errore solo se entrambi ci sono e il minimo è più alto. */
export function minMaxError(
  min: number | null | undefined,
  max: number | null | undefined,
): string | null {
  return min != null && max != null && min > max
    ? "Il minimo non può superare il massimo"
    : null
}

/** Campo numerico controllato: vuoto = null; testo non valido = resta il valore di prima (mai NaN). */
export function typedNumber(
  text: string,
  previous: number | null | undefined,
): number | null {
  const parsed = parseNumberInput(text)
  return "value" in parsed ? parsed.value : (previous ?? null)
}

/** Valore salvato → testo nel campo, con la virgola: si rilegge sempre uguale. */
export function formatNumberInput(value: unknown): string {
  return value == null || value === "" ? "" : String(value).replace(".", ",")
}
