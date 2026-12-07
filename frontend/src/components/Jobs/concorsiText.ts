// Testi della scheda «Concorsi» (spec funzioni prima del collaudo §2.8, T9): esito e requisiti in parole semplici.
import type { ConcorsoRequisito, ConcorsoRow } from "@/client"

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
  { value: "unknown", label: ESITO_LABEL.unknown },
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

export function requirementText(r: ConcorsoRequisito): string {
  switch (r.tipo) {
    case "eta":
      return `Età massima ${r.valore} anni`
    case "cittadinanza":
      return r.valore === "UE"
        ? "Cittadinanza italiana o dell'Unione europea"
        : `Cittadinanza ${r.valore}`
    case "albo":
      return `Iscrizione: ${r.valore}`
    case "titolo":
      return `Titolo di studio: ${r.valore}`
    case "patente":
      return `Patente ${r.valore}`
    case "lingua":
      return `Lingua: ${r.valore}`
    case "esperienza":
      return /^\d+$/.test(r.valore)
        ? `Esperienza: ${r.valore} anni`
        : "Esperienza richiesta"
    default:
      return r.valore
  }
}

export const STATE_MARK: Record<ConcorsoRequisito["stato"], string> = {
  ok: "✓",
  missing: "✗",
  unknown: "?",
}

export const sourceText = (r: ConcorsoRequisito) => SOURCE[r.fonte]

/** La riga sotto l'esito: che cosa manca, oppure perché non si può dire. */
export function outcomeDetail(row: ConcorsoRow): string {
  const missing = row.requisiti.filter((r) => r.stato === "missing")
  if (missing.length)
    return `Manca: ${missing.map((r) => requirementText(r)).join("; ")}`
  if (row.esito === "ok") return "Tutti i requisiti letti risultano a posto"
  if (!row.requisiti.length)
    return row.pdf
      ? "Nel PDF non ho trovato requisiti: leggili sul bando"
      : "Requisiti non trovati nella pagina: carica il PDF del bando"
  return "Alcuni requisiti non si possono verificare con i dati del profilo"
}
