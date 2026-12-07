// Testi della scheda «Concorsi» (spec funzioni prima del collaudo §2.8, T9): esito e requisiti in parole semplici.
import type { ConcorsoRequisito, ConcorsoRow } from "@/client"
import type { BadgeTone } from "@/components/ui/badge"
import { formatDate } from "@/lib/dates"

export type Esito = ConcorsoRow["esito"]

export const ESITO_LABEL: Record<Esito, string> = {
  ok: "Puoi partecipare",
  missing: "Manca un requisito",
  unknown: "Non verificabile",
}

export const ESITO_FILTERS: { value: Esito | "tutti"; label: string }[] = [
  { value: "tutti", label: "Tutti gli esiti" },
  { value: "ok", label: ESITO_LABEL.ok },
  { value: "missing", label: ESITO_LABEL.missing },
  { value: "unknown", label: "Da verificare (PDF o AI)" },
]

export type Scadenza = "aperte" | "7" | "30" | "tutte"

export const SCADENZA_FILTERS: { value: Scadenza; label: string }[] = [
  { value: "aperte", label: "Scadenza: ancora aperti" },
  { value: "7", label: "Scadono entro 7 giorni" },
  { value: "30", label: "Scadono entro 30 giorni" },
  { value: "tutte", label: "Anche scaduti" },
]

const SOURCE: Record<ConcorsoRequisito["fonte"], string> = {
  pagina: "dalla pagina",
  pdf: "dal PDF",
  ai: "letto con l'AI",
}

const EU = "italiana o dell'Unione europea"
const isEu = (v: string) => /\bue\b|unione europea|comunitari/i.test(v)

/** Il requisito come voce di elenco, senza due punti doppi. */
export function requirementText(r: ConcorsoRequisito): string {
  switch (r.tipo) {
    case "eta":
      return `Età massima ${r.valore} anni`
    case "cittadinanza":
      return `Cittadinanza ${isEu(r.valore) ? EU : r.valore}`
    case "albo":
      return `Iscrizione all'${r.valore}`
    case "titolo":
      return `Titolo di studio: ${r.valore}`
    case "patente":
      return `Patente ${r.valore}`
    case "lingua":
      return `Lingua ${r.valore}`
    case "esperienza":
      return /^\d+$/.test(r.valore)
        ? `Esperienza di ${r.valore} anni`
        : "Esperienza richiesta"
    default:
      return r.valore
  }
}

/** Che cosa manca, in una frase: «Manca l'iscrizione all'Ordine degli Ingegneri». */
export function missingText(r: ConcorsoRequisito): string {
  switch (r.tipo) {
    case "eta":
      return `Alla scadenza supererai l'età massima di ${r.valore} anni`
    case "cittadinanza":
      return `Manca la cittadinanza ${isEu(r.valore) ? EU : r.valore}`
    case "albo":
      return `Manca l'iscrizione all'${r.valore}`
    case "titolo":
      return `Manca il titolo di studio richiesto (${r.valore})`
    case "patente":
      return `Manca la patente ${r.valore}`
    case "lingua":
      return `Manca il livello di lingua richiesto (${r.valore})`
    case "esperienza":
      return /^\d+$/.test(r.valore)
        ? `Manca l'esperienza richiesta (${r.valore} anni)`
        : "Manca l'esperienza richiesta"
    default:
      return `Manca ${r.valore}`
  }
}

export const STATE_MARK: Record<ConcorsoRequisito["stato"], string> = {
  ok: "✓",
  missing: "✗",
  unknown: "?",
}

export const sourceText = (r: ConcorsoRequisito) => SOURCE[r.fonte]

/** L'etichetta dell'esito: «Non verificabile» si divide in «Serve il PDF» e «Da leggere con l'AI». */
export function outcomeBadge(row: ConcorsoRow): {
  label: string
  tone: BadgeTone
} {
  if (row.esito === "ok") return { label: ESITO_LABEL.ok, tone: "success" }
  if (row.esito === "missing")
    return { label: ESITO_LABEL.missing, tone: "destructive" }
  if (row.requisiti.length === 0)
    return row.ai_possibile
      ? { label: "Da leggere con l'AI", tone: "ai" }
      : { label: "Serve il PDF", tone: "warning" }
  return { label: ESITO_LABEL.unknown, tone: "neutral" }
}

/** La riga sotto l'esito: che cosa manca, oppure come andare avanti. */
export function outcomeDetail(row: ConcorsoRow): string {
  const missing = row.requisiti.filter((r) => r.stato === "missing")
  if (missing.length) return missing.map(missingText).join("; ")
  if (row.esito === "ok") return "Tutti i requisiti letti risultano a posto"
  if (!row.requisiti.length) {
    if (row.ai_possibile)
      return "Testo letto, nessun requisito riconosciuto: leggili con l'AI o carica il PDF"
    return row.pdf || row.ai_letto
      ? "Nessun requisito trovato: leggili sul bando"
      : "Requisiti non trovati nella pagina: carica il PDF del bando"
  }
  return "Alcuni requisiti non si possono verificare con i dati del profilo"
}

const FALLBACK_TITLE = /^Bando inPA [0-9a-f]{6,}$/i
const SOURCE_NAME: Record<string, string> = {
  inpa: "inPA",
  gu_concorsi: "Gazzetta Ufficiale",
}
export const sourceName = (fonte: string) => SOURCE_NAME[fonte] ?? fonte

/** Il titolo del bando, mai l'identificativo: senza titolo «Bando senza titolo · inPA», l'id nel suggerimento. */
export function displayTitle(row: ConcorsoRow): {
  text: string
  tooltip?: string
} {
  const title = (row.titolo ?? "").trim()
  if (title && !FALLBACK_TITLE.test(title)) return { text: title }
  return {
    text: `Bando senza titolo · ${sourceName(row.fonte)}`,
    tooltip: title ? `Identificativo: ${title.split(" ").at(-1)}` : undefined,
  }
}

const DAY = 86_400_000

/** «scade tra 5 giorni», gialla fino a 7 giorni, rossa fino a 2; più avanti la data. `today` e `deadline` aaaa-mm-gg. */
export function deadlineInfo(
  deadline: string | null | undefined,
  today: string,
): { text: string; tone: "warning" | "destructive" | null } {
  if (!deadline) return { text: "scadenza non indicata", tone: null }
  const days = Math.round(
    (Date.parse(`${deadline.slice(0, 10)}T00:00:00Z`) -
      Date.parse(`${today}T00:00:00Z`)) /
      DAY,
  )
  if (Number.isNaN(days)) return { text: "scadenza non indicata", tone: null }
  if (days < 0) return { text: "scaduto", tone: null }
  const tone = days <= 2 ? "destructive" : days <= 7 ? "warning" : null
  if (days === 0) return { text: "scade oggi", tone }
  if (days === 1) return { text: "scade domani", tone }
  if (days <= 7) return { text: `scade tra ${days} giorni`, tone }
  return { text: `scade il ${formatDate(deadline)}`, tone }
}

export const FOLLOW_HINT =
  "Potrai seguirlo dopo la prossima ricerca, quando sarà valutato."
export const FOLLOW_HINT_NO_AI =
  "Potrai seguirlo quando sarà valutato: prima collega un'AI in Impostazioni › AI."
export const AI_HINT_NO_AI =
  "Per leggerlo con l'AI collega prima un'AI in Impostazioni › AI."
