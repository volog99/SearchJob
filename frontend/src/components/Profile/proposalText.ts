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

export function summarize(value: Record<string, unknown>): string {
  return Object.entries(value)
    .filter(([k, v]) => k !== "source" && v && typeof v !== "object")
    .map(([, v]) => String(v))
    .join(" · ")
}
