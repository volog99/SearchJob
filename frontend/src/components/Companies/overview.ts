// Panoramica per azienda (R10a): linguette, filtro, ricerca dal link, richiamo delle agenzie. Funzioni pure.
import type { AgencyOut, CompanyRow } from "@/client"
import { formatDate, serverDate } from "@/lib/dates"

export type OverviewTab = "tutte" | "annunci" | "cand" | "agenzie"
export type Order = "nome" | "ultimo"

export const matchesTab = (r: CompanyRow, tab: OverviewTab) =>
  tab === "tutte" ||
  (tab === "annunci" && r.jobs.length > 0) ||
  (tab === "cand" && r.applications.length > 0) ||
  (tab === "agenzie" && r.agency != null)

/** Nome, comune o settore contengono il testo (senza badare alle maiuscole). */
export function matchesQuery(r: CompanyRow, q: string) {
  const text = q.trim().toLowerCase()
  if (!text) return true
  return [r.name, r.municipality, r.sector].some((v) =>
    (v ?? "").toLowerCase().includes(text),
  )
}

/**
 * L'azienda a cui porta un link da Candidature o Contatti: per id, per nome normalizzato o per come è scritta
 * negli annunci. Un nome che non c'è non porta a un'azienda a caso.
 */
export function findRow(rows: CompanyRow[], c?: string) {
  const wanted = c?.trim().toLowerCase()
  if (!wanted) return undefined
  return rows.find(
    (r) =>
      r.company_id === c ||
      r.key === wanted ||
      r.aliases.some((a) => a.trim().toLowerCase() === wanted),
  )
}

const time = (r: CompanyRow) =>
  r.last_contact ? serverDate(r.last_contact).getTime() : -Infinity

export function sortRows(rows: CompanyRow[], order: Order) {
  const byName = (a: CompanyRow, b: CompanyRow) =>
    a.name.localeCompare(b.name, "it", { sensitivity: "base" })
  return [...rows].sort(
    order === "ultimo" ? (a, b) => time(b) - time(a) || byName(a, b) : byName,
  )
}

export const lastContactText = (r: CompanyRow) =>
  r.last_contact ? formatDate(r.last_contact) : "mai"

const ATS: Record<string, string> = {
  greenhouse: "Greenhouse",
  lever: "Lever",
  workday: "Workday",
  smartrecruiters: "SmartRecruiters",
  inrecruiting: "InRecruiting",
  workable: "Workable",
  ashby: "Ashby",
  recruitee: "Recruitee",
  teamtailor: "Teamtailor",
  personio: "Personio",
  bamboohr: "BambooHR",
  breezy: "Breezy",
  factorial: "Factorial",
  join: "JOIN",
  manatal: "Manatal",
  pinpoint: "Pinpoint",
}

export const atsName = (system: string) => ATS[system] ?? system

/** «ogni 14 giorni · il 9 dic» oppure «era il 9 dic, in ritardo»; senza date non si inventa un giorno. */
export function recallText(a: AgencyOut) {
  const every = `ogni ${a.recall_every_days} giorni`
  if (!a.next_recall_on)
    return `${every} · manca la data dell'iscrizione o della prima chiamata`
  const day = formatDate(a.next_recall_on)
  return a.overdue
    ? `${every} · era il ${day}, in ritardo`
    : `${every} · il ${day}`
}

/** L'azienda a cui si può preparare una candidatura spontanea dalla scheda: conosciuta, non esclusa né già
 *  contattata, con un'email trovata. Altrimenti `null` (il pulsante non c'è). */
export function spontaneousTarget(
  row: Pick<CompanyRow, "company_id" | "excluded">,
  found:
    | {
        company: { id?: string }
        excluded: string | null
        contacts: { kind: string }[]
      }[]
    | undefined,
): string | null {
  if (!row.company_id || row.excluded) return null
  const c = found?.find((f) => f.company.id === row.company_id)
  return c && !c.excluded && c.contacts.some((x) => x.kind === "email")
    ? row.company_id
    : null
}
