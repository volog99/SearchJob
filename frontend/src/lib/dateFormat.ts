// Formato delle date (Impostazioni › Generale): sceglie come si scrivono le date in tutta l'app; resta in questo browser.
export const DATE_FORMATS = [
  { id: "numerico", label: "24/11/2026" },
  { id: "esteso", label: "24 nov 2026" },
  { id: "iso", label: "2026-11-24" },
] as const

export type DateFormat = (typeof DATE_FORMATS)[number]["id"]

const KEY = "searchjob:formato-date"

export function readDateFormat(): DateFormat {
  try {
    const saved = localStorage.getItem(KEY)
    return DATE_FORMATS.find((f) => f.id === saved)?.id ?? "numerico"
  } catch {
    return "numerico"
  }
}

export function saveDateFormat(format: DateFormat) {
  try {
    if (format === "numerico") localStorage.removeItem(KEY)
    else localStorage.setItem(KEY, format)
  } catch {
    // archivio del browser non disponibile: resta il formato di serie
  }
}

/** Il formato salvato per l'utente sul server diventa quello di questo browser (le pagine lo leggono da qui). */
export function adoptDateFormat(value: string | null | undefined) {
  saveDateFormat(DATE_FORMATS.find((f) => f.id === value)?.id ?? "numerico")
}
