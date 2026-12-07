// Linguette della pagina Candidature (prototipo `P.candidature`): Tutte, Da fare entro domani, In attesa di risposta,
// Chiuse. Ogni candidatura sta in una sola delle ultime tre; il conteggio e l'elenco usano la stessa funzione.
import type { ApplicationOut } from "@/client"
import { isUncertain } from "./outcome"

export type Filter = "tutte" | "fare" | "attesa" | "chiuse" | "da_solo"
export const FILTERS: [Filter, string][] = [
  ["tutte", "Tutte"],
  ["fare", "Da fare entro domani"],
  ["attesa", "In attesa di risposta"],
  ["chiuse", "Chiuse"],
  ["da_solo", "Inviate da solo"],
]

type Slim = Pick<
  ApplicationOut,
  "status" | "interview_at" | "followup_draft" | "followup_sent_at" | "sent_by"
> &
  Pick<ApplicationOut, "outcome">

/** Fine di domani nell'ora del PC: un colloquio più in là è «in attesa», non «da fare». */
function endOfTomorrow(now: Date): number {
  const d = new Date(now)
  d.setDate(d.getDate() + 2)
  d.setHours(0, 0, 0, 0)
  return d.getTime()
}

export function bucketOf(
  app: Slim,
  now: Date = new Date(),
): Exclude<Filter, "tutte" | "da_solo"> {
  if (isUncertain(app)) return "fare"
  switch (app.status) {
    case "rifiutata":
    case "ritirata":
      return "chiuse"
    case "inviata":
      return app.followup_draft && !app.followup_sent_at ? "fare" : "attesa"
    case "colloquio": {
      const at = app.interview_at ? new Date(app.interview_at).getTime() : null
      // senza data c'è ancora da fissarla; con una data lontana si aspetta
      return at !== null && at >= endOfTomorrow(now) ? "attesa" : "fare"
    }
    default:
      // bozza, da confermare, serve intervento, in preparazione, risposta da leggere, offerta da valutare
      return "fare"
  }
}

export function inFilter(
  app: Slim,
  filter: Filter,
  now: Date = new Date(),
): boolean {
  if (filter === "da_solo") return app.sent_by === "da_solo" // si somma alle altre
  return filter === "tutte" || bucketOf(app, now) === filter
}

export function countBy(
  apps: Slim[],
  now: Date = new Date(),
): Record<Filter, number> {
  const out: Record<Filter, number> = {
    tutte: apps.length,
    fare: 0,
    attesa: 0,
    chiuse: 0,
    da_solo: apps.filter((a) => a.sent_by === "da_solo").length,
  }
  for (const a of apps) out[bucketOf(a, now)] += 1
  return out
}

export const isFilter = (v: unknown): v is Filter =>
  FILTERS.some(([f]) => f === v)

const REPLIED = new Set(["risposta", "colloquio", "offerta", "rifiutata"])

type Summarized = Slim & Pick<ApplicationOut, "sent_at">

/** Sottotitolo della pagina: «N inviate · 2 risposte: un colloquio il … e un'offerta da valutare · N bozze da
 * controllare». Solo ciò che c'è: nessuna riga vuota, niente «0 risposte: …». */
export function summaryLine(
  apps: Summarized[],
  fmt: (iso: string) => string,
  now: Date = new Date(),
): string {
  const sent = apps.filter((a) => a.sent_at).length
  const replied = apps.filter((a) => REPLIED.has(a.status))
  const parts = [`${sent} ${sent === 1 ? "inviata" : "inviate"}`]
  if (replied.length > 0) {
    const detail: string[] = []
    const next = apps
      .filter(
        (a) =>
          a.interview_at && new Date(a.interview_at).getTime() >= now.getTime(),
      )
      .map((a) => a.interview_at as string)
      .sort()[0]
    if (next) detail.push(`un colloquio ${fmt(next)}`)
    const offers = apps.filter((a) => a.status === "offerta").length
    if (offers > 0)
      detail.push(
        offers === 1
          ? "un'offerta da valutare"
          : `${offers} offerte da valutare`,
      )
    const word = replied.length === 1 ? "risposta" : "risposte"
    parts.push(
      `${replied.length} ${word}${detail.length ? `: ${detail.join(" e ")}` : ""}`,
    )
  }
  const drafts = apps.filter((a) =>
    ["anteprima", "pronta"].includes(a.status),
  ).length
  if (drafts > 0)
    parts.push(
      `${drafts} ${drafts === 1 ? "bozza da controllare" : "bozze da controllare"}`,
    )
  return parts.join(" · ")
}
