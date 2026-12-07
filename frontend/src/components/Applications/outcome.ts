/** Parole dell'esito dell'invio (spec dell'invio §4.6); vuoto = invio non tracciato, non si mostra nulla. */
const WORDS: Record<string, string> = {
  confermata: "Confermata",
  in_attesa: "In attesa di conferma",
  incerto: "Esito incerto",
}

export const outcomeWord = (outcome: string | null | undefined) =>
  outcome ? (WORDS[outcome] ?? null) : null

/** Motivo di un'azienda preferita (`gate.PREFERRED` nel backend). */
export const waitsForPreferred = (app: {
  status: string
  reason?: string | null
}) =>
  ["anteprima", "pronta"].includes(app.status) &&
  !!app.reason?.startsWith("Azienda tra le preferite")

/** Esito incerto ancora da decidere: tocca al capo, anche se lo stato è «inviata». */
export const isUncertain = (app: { status: string; outcome?: string | null }) =>
  app.outcome === "incerto" &&
  ["inviata", "serve_intervento", "pronta", "anteprima"].includes(app.status)
