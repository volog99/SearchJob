// Testi delle proposte di dati dal documento (da confermare e già aggiunte).
export const LABELS: Record<string, string> = {
  work: "Aggiungi esperienza",
  education: "Aggiungi titolo di studio",
  skills: "Aggiungi competenza",
  languages: "Aggiungi lingua",
  attestati: "Aggiungi attestato",
  patenti: "Aggiungi patente",
  certificates: "Aggiungi certificazione",
  basics: "Aggiorna dati personali",
}

const ATTESTATO_PARTS: [string, string][] = [
  ["nome", ""],
  ["ente", ""],
  ["data", ""],
  ["durata", "durata "],
  ["esito", "esito "],
  ["numero", "n. "],
  ["scadenza", "scade "],
]

/** Il dato proposto in una riga: l'attestato con le etichette (durata, esito, numero, scadenza), gli altri come sono. */
export function summarizeProposal(
  path: string,
  value: Record<string, unknown>,
): string {
  if (path !== "attestati") return summarize(value)
  return ATTESTATO_PARTS.filter(([k]) => value[k])
    .map(([k, label]) => `${label}${value[k]}`)
    .join(" · ")
}

const KNOWN_KIND =
  /cv|curriculum|attestat|diploma|patent|laurea|certific|corso/i

/** Titolo dell'elenco dei dati di un documento: un documento generico (busta paga, contratto…) chiede «Dove li metto?». */
export function proposalsTitle(doc: {
  doc_type?: string | null
  category?: string | null
}): string {
  if (!doc.doc_type || doc.category === "identita" || doc.category === "salute")
    return "Dati letti"
  return KNOWN_KIND.test(doc.doc_type) ? "Dati letti" : "Dove li metto?"
}

export function summarize(value: Record<string, unknown>): string {
  return Object.entries(value)
    .filter(([k, v]) => k !== "source" && v && typeof v !== "object")
    .map(([, v]) => String(v))
    .join(" · ")
}
