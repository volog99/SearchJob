// Testi dell'indagine su chi assume (spec indagine §8).
import type { Alarm, Evidence, SourceStatus, SubjectOut } from "@/client"
import { romeDay, serverDate } from "@/lib/dates"

export const SUBJECT_LABELS: Record<SubjectOut["kind"], string> = {
  azienda: "Azienda",
  agenzia: "Agenzia",
  persona: "Selezionatore",
}

export const ALARM_LABELS: Record<Alarm["tipo"], string> = {
  truffa: "Possibile truffa",
  cause: "Cause",
  stipendi_in_ritardo: "Stipendi in ritardo",
  licenziamenti: "Licenziamenti",
  annuncio_fantasma: "Annuncio fantasma",
  crisi: "Crisi",
  altro: "Da sapere",
}

export const SOURCE_LABELS: Record<SourceStatus["status"], string> = {
  letta: "Letta",
  vuota: "Vuota",
  attesa_capo: "Aspetta te",
  bloccata: "Bloccata",
  errore: "Errore",
  saltata: "Saltata",
}

export const MATCH_LABELS: Record<NonNullable<Evidence["match"]>, string> = {
  certa: "riguarda il soggetto",
  probabile: "probabilmente il soggetto",
  incerta: "potrebbe riguardare un omonimo",
}

/** «it.trustpilot.com» → «Trustpilot»; «motore» e «annuncio» restano parole. */
export function siteName(site: string): string {
  const parts = site.replace(/^www\./, "").split(".")
  let i = Math.max(0, parts.length - 2)
  if (i > 0 && ["co", "com"].includes(parts[i])) i -= 1
  return parts[i].charAt(0).toUpperCase() + parts[i].slice(1)
}

/** «Glassdoor · 03/2026»; senza data solo il sito. */
export const sourceLabel = (site: string, date?: string | null) =>
  date
    ? `${siteName(site)} · ${date.slice(5, 7)}/${date.slice(0, 4)}`
    : siteName(site)

/** Lo stesso sito può comparire più volte (pagine o soggetti diversi). */
export const sourceKey = (s: SourceStatus) =>
  `${s.site}|${s.status}|${s.url ?? ""}`

/** «03/12» nel giorno di Roma: l'orario del server si legge con `lib/dates` (regola 164). */
export function dayMonth(iso: string): string {
  const day = romeDay(serverDate(iso))
  return `${day.slice(8, 10)}/${day.slice(5, 7)}`
}

export const webUrl = (url?: string | null) =>
  url && /^https?:\/\//i.test(url) ? url : undefined
