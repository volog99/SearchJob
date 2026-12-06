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

const SHORT_DAY = new Intl.DateTimeFormat("it-IT", {
  timeZone: "Europe/Rome",
  day: "numeric",
  month: "short",
})
const romeDay = (d: Date) => isoMinute(d).slice(0, 10)

/** Quando è arrivata una notizia: l'ora se è di oggi, «ieri», altrimenti «3 dic». */
export function newsTime(iso: string, now: Date = new Date()): string {
  const at = new Date(iso)
  if (Number.isNaN(at.getTime())) return ""
  if (romeDay(at) === romeDay(now)) return TIME.format(at)
  const yesterday = new Date(now.getTime() - 24 * 3600 * 1000)
  if (romeDay(at) === romeDay(yesterday)) return "ieri"
  return SHORT_DAY.format(at).replace(".", "")
}
