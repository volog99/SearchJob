// Valori del CatalogPicker (spec Selezione rapida §2) e conversioni da/verso i testi salvati.
export type CatalogValue = {
  id: string | null
  label: string
  custom?: boolean
}

/** Testi salvati (anche il vecchio formato con le virgole) → valori del selettore. */
export function fromLabels(
  saved: string[] | string | null | undefined,
): CatalogValue[] {
  const list = typeof saved === "string" ? saved.split(",") : (saved ?? [])
  return list
    .map((label) => label.trim())
    .filter(Boolean)
    .map((label) => ({ id: null, label }))
}

export const toLabels = (values: CatalogValue[]) => values.map((v) => v.label)

/** Un solo testo (es. la zona) → al massimo un valore. */
export const fromLabel = (saved: string | null | undefined) =>
  fromLabels(saved ? [saved] : [])
