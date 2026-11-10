// Date e orari per l'utente: sempre in italiano e nell'ora di Roma (regola 57).
// Il server salva in UTC; SQLite rende gli orari senza fuso, che vanno letti come UTC (non come ora locale).

const HAS_ZONE = /(Z|[+-]\d{2}:?\d{2})$/i

/** Orario del server → Date: senza fuso = UTC. */
export function serverDate(iso: string): Date {
  const text = iso.trim()
  const isDateTime = text.includes("T")
  return new Date(isDateTime && !HAS_ZONE.test(text) ? `${text}Z` : text)
}

const DATE_TIME = new Intl.DateTimeFormat("it-IT", {
  timeZone: "Europe/Rome",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
})

/** «14/11/2026, 10:30» nell'ora di Roma; un testo non leggibile resta com'è. */
export function formatDateTime(iso: string): string {
  const d = serverDate(iso)
  return Number.isNaN(d.getTime()) ? iso : DATE_TIME.format(d)
}

const DATE = new Intl.DateTimeFormat("it-IT", {
  timeZone: "Europe/Rome",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
})

/** «24/11/2026» nel giorno di Roma; un testo non leggibile resta com'è. */
export function formatDate(iso: string): string {
  const d = serverDate(iso)
  return Number.isNaN(d.getTime()) ? iso : DATE.format(d)
}

export const looksLikeDateTime = (text: string) =>
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(text.trim())
