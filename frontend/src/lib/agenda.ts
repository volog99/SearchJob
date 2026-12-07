// Testi dell'agenda del Pannello e della spesa AI nella barra di stato (R9, F54): funzioni pure, provate senza rete.
import type { AgendaItem, AgendaOut, SpendOut } from "@/client"
import { serverDate } from "@/lib/dates"

const ROME = "Europe/Rome"

function romeDay(d: Date): string {
  return d.toLocaleDateString("sv-SE", { timeZone: ROME }) // AAAA-MM-GG
}

/** «oggi», «domani», «tra 3 giorni», «mercoledì 9 dicembre» oltre la settimana; sempre ora di Roma. */
export function dayLabel(when: string, now: Date = new Date()): string {
  const d = serverDate(when)
  const diff = Math.round(
    (Date.parse(romeDay(d)) - Date.parse(romeDay(now))) / 86_400_000,
  )
  if (diff === 0) return "oggi"
  if (diff === 1) return "domani"
  if (diff > 1 && diff < 7) return `tra ${diff} giorni`
  return d.toLocaleDateString("it-IT", {
    timeZone: ROME,
    weekday: "long",
    day: "numeric",
    month: "long",
  })
}

export function timeLabel(item: Pick<AgendaItem, "when" | "all_day">): string {
  if (item.all_day) return "scade"
  return serverDate(item.when).toLocaleTimeString("it-IT", {
    timeZone: ROME,
    hour: "2-digit",
    minute: "2-digit",
  })
}

/** «10:00–10:45» se la durata è nota (campo `end` del server), altrimenti solo l'ora: niente durate inventate. */
export function rangeLabel(
  item: Pick<AgendaItem, "when" | "all_day"> & { end?: string | null },
): string {
  const start = timeLabel(item)
  if (item.all_day || !item.end) return start
  return `${start}–${timeLabel({ when: item.end, all_day: false })}`
}

/** Gli impegni di oggi in ordine d'ora: la «linea del giorno». */
export function todayLine(
  agenda: AgendaOut,
  now: Date = new Date(),
): AgendaItem[] {
  return [agenda.next, ...agenda.later]
    .filter((i): i is AgendaItem => Boolean(i) && !i?.all_day)
    .filter((i) => romeDay(serverDate(i.when)) === romeDay(now))
    .sort((a, b) => serverDate(a.when).getTime() - serverDate(b.when).getTime())
}

/** «tra 5 h 48 min» per un impegno di oggi con un'ora: niente per scadenze, giorni dopo o ora passata. */
export function countdownLabel(
  item: Pick<AgendaItem, "when" | "all_day">,
  now: Date = new Date(),
): string | null {
  if (item.all_day) return null
  const d = serverDate(item.when)
  if (romeDay(d) !== romeDay(now)) return null
  const minutes = Math.round((d.getTime() - now.getTime()) / 60_000)
  if (minutes <= 0) return null
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  if (h === 0) return `tra ${m} min`
  return m === 0 ? `tra ${h} h` : `tra ${h} h ${m} min`
}

export function euro(value: number): string {
  const digits = Number.isInteger(value) ? 0 : 2
  return `${value.toLocaleString("it-IT", { minimumFractionDigits: digits, maximumFractionDigits: 2 })} €`
}

/** «Spesa AI di dicembre 0,38 € di 5 €»: senza tetto solo la spesa. */
export function spendLabel(spend: SpendOut): string {
  if (!spend.cap_eur)
    return `Spesa AI di ${spend.month_name} ${euro(spend.spent_eur)}`
  const base = `Spesa AI di ${spend.month_name} ${euro(spend.capped_eur ?? 0)} di ${euro(spend.cap_eur)}`
  return (spend.uncapped_eur ?? 0) > 0
    ? `${base} (e ${euro(spend.uncapped_eur ?? 0)} senza tetto)`
    : base
}

/** Frase al passaggio: chi paga, il tetto e il ritmo del mese. */
export function spendHint(spend: SpendOut): string {
  const who =
    "La paghi tu al fornitore con la tua chiave: SearchJob non ha la tua carta."
  if (!spend.cap_eur)
    return `${who} Nessun tetto impostato: si può mettere in Impostazioni › Intelligenza artificiale.`
  const pace =
    spend.under_pace === null
      ? ""
      : spend.under_pace
        ? " Sei sotto il ritmo del mese."
        : " Stai spendendo più in fretta del ritmo del mese."
  return `${who} Al tetto di ${euro(spend.cap_eur)} al mese passo al modello sul PC, se c'è, altrimenti mi fermo.${pace}`
}
