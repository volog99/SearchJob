// Data e ora in parole italiane per l'intestazione («Giovedì 3 dicembre 2026 · 10:42»), sempre a ora di Roma.

const DAY = new Intl.DateTimeFormat("it-IT", {
  timeZone: "Europe/Rome",
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric",
})
const TIME = new Intl.DateTimeFormat("it-IT", {
  timeZone: "Europe/Rome",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
})

const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/** «Giovedì 3 dicembre 2026 · 10:42». */
export function dateAndTime(date: Date): string {
  return `${capital(DAY.format(date))} · ${TIME.format(date)}`
}

/** Valore per l'attributo `datetime` di `<time>` (minuti, ora di Roma). */
export function isoMinute(date: Date): string {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      timeZone: "Europe/Rome",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    })
      .formatToParts(date)
      .map((x) => [x.type, x.value]),
  )
  return `${p.year}-${p.month}-${p.day}T${p.hour === "24" ? "00" : p.hour}:${p.minute}`
}

/** Millisecondi al prossimo scatto del minuto (più un soffio, perché l'orologio non resti indietro). */
export const msToNextMinute = (now: Date): number =>
  60000 - (now.getSeconds() * 1000 + now.getMilliseconds()) + 50
