// Date e orari per l'utente: sempre in italiano e nell'ora di Roma (regola 57).
// Il server salva in UTC; SQLite rende gli orari senza fuso, che vanno letti come UTC (non come ora locale).

import { type DateFormat, readDateFormat } from "./dateFormat"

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
  if (Number.isNaN(d.getTime())) return iso
  const format = readDateFormat()
  if (format === "numerico") return DATE_TIME.format(d)
  const p = romeParts(d)
  return `${chosenDay(p.day, format)}, ${p.time}`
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
  if (Number.isNaN(d.getTime())) return iso
  const format = readDateFormat()
  return format === "numerico"
    ? DATE.format(d)
    : chosenDay(romeParts(d).day, format)
}

/** «09:12» nell'ora di Roma (per «Aperta dalle 09:12»); un testo non leggibile resta com'è. */
export function formatTime(iso: string): string {
  const d = serverDate(iso)
  return Number.isNaN(d.getTime()) ? iso : romeParts(d).time
}

/** Giorno «2026-12-03» scritto nel formato scelto (esteso: «3 dic 2026»). */
function chosenDay(day: string, format: DateFormat): string {
  if (format === "iso") return day
  const [y, m, d] = day.split("-").map(Number)
  return `${d} ${MONTHS_IT[m - 1].slice(0, 3)} ${y}`
}

export const looksLikeDateTime = (text: string) =>
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(text.trim())

// Mesi scritti a mano: nei test (bun) Intl non ha la lingua italiana (regola 205).
const MONTHS_IT = [
  "gennaio",
  "febbraio",
  "marzo",
  "aprile",
  "maggio",
  "giugno",
  "luglio",
  "agosto",
  "settembre",
  "ottobre",
  "novembre",
  "dicembre",
]

/** «apr 2018» da «2018-04» o «2018-04-15»; un anno solo o un testo libero restano come sono (G20). */
export function formatMonthYear(value: string): string {
  const m = /^(\d{4})-(\d{2})/.exec(value.trim())
  const month = m ? MONTHS_IT[Number(m[2]) - 1] : undefined
  return m && month ? `${month.slice(0, 3)} ${m[1]}` : value
}

/** Periodo di un'esperienza: «apr 2018 – giu 2026», senza fine «– oggi»; vuoto se non c'è nulla. */
export function formatPeriod(
  start?: string | null,
  end?: string | null,
): string {
  if (!start && !end) return ""
  return `${start ? formatMonthYear(start) : "?"} – ${end ? formatMonthYear(end) : "oggi"}`
}

/** «10 nov» da un giorno «2026-11-10» (senza fuso: è già il giorno giusto). */
export function formatDayMonth(day: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(day)
  if (!m) return day
  const month = MONTHS_IT[Number(m[2]) - 1]
  return month ? `${Number(m[3])} ${month.slice(0, 3)}` : day
}

/** «10 novembre» per la data di oggi (ora locale di chi guarda). */
export function formatDayMonthLong(date: Date): string {
  return `${date.getDate()} ${MONTHS_IT[date.getMonth()]}`
}

// Parti numeriche nell'ora di Roma (indipendenti dalla lingua di Intl).
const ROME_PARTS = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Europe/Rome",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
})

function romeParts(d: Date) {
  const p = Object.fromEntries(
    ROME_PARTS.formatToParts(d).map((x) => [x.type, x.value]),
  )
  return {
    day: `${p.year}-${p.month}-${p.day}`,
    time: `${p.hour}:${p.minute}`,
  }
}

/** Il giorno di Roma «2026-11-11» (non quello UTC: vicino a mezzanotte cambiano). */
export const romeDay = (d: Date) => romeParts(d).day

/** Orario del server → valore di un campo `datetime-local` nell'ora di Roma. */
export function romeInputValue(iso?: string | null): string {
  if (!iso) return ""
  const d = serverDate(iso)
  if (Number.isNaN(d.getTime())) return ""
  const p = romeParts(d)
  return `${p.day}T${p.time}`
}

/** Valore di un campo `datetime-local` (ora di Roma) → ISO in UTC per il server. */
export function romeInputToIso(value: string): string | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(value)
  if (!m) return null
  const [y, mo, d, h, mi] = m.slice(1).map(Number)
  const wanted = Date.UTC(y, mo - 1, d, h, mi)
  let guess = wanted
  for (let i = 0; i < 2; i++) {
    // differenza tra l'ora di Roma dell'istante provato e quella voluta (gestisce l'ora legale)
    const shown = romeInputValue(new Date(guess).toISOString())
    const [sd, st] = shown.split("T")
    const [sy, smo, sdd] = sd.split("-").map(Number)
    const [sh, smi] = st.split(":").map(Number)
    guess += wanted - Date.UTC(sy, smo - 1, sdd, sh, smi)
  }
  return new Date(guess).toISOString()
}

/** «Scaduta da N giorni» per un giorno «AAAA-MM-GG» prima di `today` (stesso formato); altrimenti vuoto (G24). */
export function overdueText(day: string, today: string): string {
  const a = Date.parse(`${day.slice(0, 10)}T00:00:00Z`)
  const b = Date.parse(`${today.slice(0, 10)}T00:00:00Z`)
  if (Number.isNaN(a) || Number.isNaN(b) || a >= b) return ""
  const n = Math.round((b - a) / 86_400_000)
  return `Scaduta da ${n} ${n === 1 ? "giorno" : "giorni"}`
}

/** «7 dic, 16:58» nell'ora di Roma: per le colonne strette; un testo non leggibile resta com'è. */
export function formatShort(iso: string): string {
  const d = serverDate(iso)
  if (Number.isNaN(d.getTime())) return iso
  const p = romeParts(d)
  return `${formatDayMonth(p.day)}, ${p.time}`
}

/** «oggi alle 16:30», «domani alle 16:30», «il 7 dic alle 16:30»: per le frasi. `now` serve ai test. */
export function formatWhen(iso: string, now: Date = new Date()): string {
  const d = serverDate(iso)
  if (Number.isNaN(d.getTime())) return iso
  const p = romeParts(d)
  const today = Date.parse(`${romeDay(now)}T00:00:00Z`)
  const days = Math.round(
    (Date.parse(`${p.day}T00:00:00Z`) - today) / 86_400_000,
  )
  const day =
    days === 0 ? "oggi" : days === 1 ? "domani" : `il ${formatDayMonth(p.day)}`
  return `${day} alle ${p.time}`
}
