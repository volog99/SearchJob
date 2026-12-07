// Testi dell'indagine su chi assume (spec indagine §8).
import type { Alarm, Evidence, SourceStatus, SubjectOut } from "@/client"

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
  letta: "letta",
  vuota: "vuota",
  attesa_capo: "aspetta te",
  bloccata: "bloccata",
  errore: "errore",
  saltata: "saltata",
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

export const monthYear = (date?: string | null) =>
  date ? `${date.slice(5, 7)}/${date.slice(0, 4)}` : "data non indicata"

export const dayMonth = (iso: string) =>
  new Date(iso).toLocaleDateString("it-IT", {
    day: "2-digit",
    month: "2-digit",
  })

export const webUrl = (url?: string | null) =>
  url && /^https?:\/\//i.test(url) ? url : undefined
