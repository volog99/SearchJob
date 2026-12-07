// Testi della pagina Aziende: niente codici del server in chiaro e messaggi veri dopo «Prepara selezionate».
import { plural } from "@/lib/italian"

const FOUND_BY: Record<string, string> = {
  manual: "a mano",
  osm: "OpenStreetMap",
  places: "Google Maps",
  web: "ricerca web",
}

/** Da dove viene l'azienda: «a mano, OpenStreetMap». */
export const foundBy = (codes: string[]) =>
  codes.map((c) => FOUND_BY[c] ?? c).join(", ")

const OUTCOME: Record<string, string> = {
  contattata: "contattata",
  non_interessata: "non interessata",
  da_richiamare: "da richiamare",
  non_contattare: "non contattare",
}

/** Esito di un contatto a mano; un testo libero (es. «email rimbalzata») resta com'è. */
export const outcomeText = (outcome: string) => OUTCOME[outcome] ?? outcome

export type PreparedSummary = {
  kind: "success" | "warning" | "error"
  text: string
  tab: "invio" | "mano" | null
}

/** Cosa è successo davvero alle aziende scelte, e quale scheda aprire. */
export function preparedSummary(
  items: { status?: string | null }[],
): PreparedSummary {
  const count = (...s: string[]) =>
    items.filter((i) => s.includes(i.status ?? "")).length
  const ready = count("draft", "queued")
  const fix = count("intervento")
  const manual = count("manual")
  if (!items.length)
    return {
      kind: "error",
      text: "Nessuna azienda preparata: quelle scelte sono già in coda, contattate di recente o escluse.",
      tab: null,
    }
  const parts = [
    ready &&
      `${plural(ready, "lettera pronta", "lettere pronte")} in «Da inviare»`,
    fix &&
      `${plural(fix, "lettera da sistemare", "lettere da sistemare")} in «Da inviare»`,
    manual &&
      `${plural(manual, "azienda senza email", "aziende senza email")} da contattare a mano: la trovi in «Da contattare a mano»`,
  ].filter(Boolean)
  return {
    kind: ready ? "success" : "warning",
    text: `${parts.join("; ")}.`,
    tab: ready || fix ? "invio" : "mano",
  }
}

const plain = (s: string) =>
  s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()

type Named = {
  company: {
    name?: string | null
    municipality?: string | null
    domain?: string | null
  }
}

/** Una riga «da inviare» o «a mano» passa il filtro se la sua azienda lo passa; senza azienda nota, solo a filtro vuoto. */
export function matchesOutreach(
  o: { company_id: string },
  byId: Map<string | undefined, Named>,
  query: string,
): boolean {
  const c = byId.get(o.company_id)
  return c ? matchesCompany(c, query) : !query.trim()
}

/** Numero accanto alla linguetta: «N» o, con un filtro attivo, «N di M». */
export const countText = (shown: number, total: number, query: string) =>
  query.trim() ? `${shown} di ${total}` : String(total)

/** Filtro «per nome o comune» della pagina Aziende: senza accenti né maiuscole; vuoto = tutte. */
export function matchesCompany(
  row: {
    company: {
      name?: string | null
      municipality?: string | null
      domain?: string | null
    }
  },
  query: string,
): boolean {
  const q = plain(query.trim())
  if (!q) return true
  const { name, municipality, domain } = row.company
  return plain(`${name ?? ""} ${municipality ?? ""} ${domain ?? ""}`).includes(
    q,
  )
}
