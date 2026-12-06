// «Prossimo passo» di una candidatura (prototipo R8): una frase che dice che cosa fare adesso, calcolata dai dati
// che il server già manda (stato, colloquio fissato, sollecito pronto, motivo del blocco). Mai un codice.
import type { ApplicationOut } from "@/client"
import { formatDateTime } from "@/lib/dates"

type Step = Pick<
  ApplicationOut,
  | "status"
  | "reason"
  | "interview_at"
  | "followup_draft"
  | "followup_sent_at"
  | "self_reported"
>

/** Frase breve per la colonna «Prossimo passo»; `now` serve ai test. */
export function nextStep(app: Step, now: Date = new Date()): string {
  const interview = app.interview_at ? new Date(app.interview_at) : null
  if (interview && interview.getTime() >= now.getTime())
    return `Colloquio il ${formatDateTime(app.interview_at as string)}`
  switch (app.status) {
    case "anteprima":
      return "Rileggi e conferma l'invio"
    case "pronta":
      return "Conferma l'invio"
    case "serve_intervento":
      return app.reason ?? "Serve il tuo intervento"
    case "preparazione":
    case "in_compilazione":
      return "Aspetta: la sto preparando"
    case "risposta":
      return "Leggi la risposta e decidi"
    case "colloquio":
      return "Prepara il colloquio"
    case "offerta":
      return "Valuta l'offerta"
    case "rifiutata":
    case "ritirata":
      return "Chiusa: nessun passo"
    case "inviata":
      if (app.followup_draft && !app.followup_sent_at)
        return "Sollecito pronto: rivedilo"
      return "Aspetta una risposta"
    default:
      return "—"
  }
}
