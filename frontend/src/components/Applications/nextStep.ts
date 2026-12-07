// «Prossimo passo» di una candidatura (prototipo R8): una frase che dice che cosa fare adesso, calcolata dai dati
// che il server già manda (stato, colloquio fissato, sollecito pronto, motivo del blocco). Mai un codice.
import type { ApplicationOut } from "@/client"
import { formatDateTime, formatShort } from "@/lib/dates"
import { isUncertain } from "./outcome"

type Step = Pick<
  ApplicationOut,
  | "status"
  | "reason"
  | "interview_at"
  | "followup_draft"
  | "followup_sent_at"
  | "self_reported"
  | "outcome"
>

/** Frase breve per la colonna «Prossimo passo»; `now` serve ai test. */
export function nextStep(app: Step, now: Date = new Date()): string {
  if (isUncertain(app)) return "Controlla se è partita"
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

export type StepLines = {
  /** Riga in alto: quando (data del colloquio, «Oggi», «da 4 giorni»). */
  when: string
  /** Riga sotto: cosa fare. */
  what: string
  /** In grassetto: tocca all'utente adesso (bozza o invio da confermare). */
  urgent: boolean
}

/** Le due righe della colonna «Prossimo passo» (prototipo R8b): la data in alto, il motivo sotto. */
export function nextStepLines(
  app: Step & Pick<ApplicationOut, "sent_at">,
  now: Date = new Date(),
): StepLines {
  const what = nextStep(app, now)
  if (isUncertain(app)) return { when: "Oggi", what, urgent: true }
  const urgent = ["anteprima", "pronta", "serve_intervento"].includes(
    app.status,
  )
  const interview = app.interview_at ? new Date(app.interview_at) : null
  if (interview && interview.getTime() >= now.getTime())
    return {
      when: formatShort(app.interview_at as string),
      what: nextStep({ ...app, interview_at: null }, now), // la data è già sopra: sotto, cosa fare
      urgent,
    }
  if (["rifiutata", "ritirata"].includes(app.status))
    return { when: "—", what, urgent }
  if (app.sent_at && app.status === "inviata") {
    const days = Math.floor(
      (now.getTime() - new Date(app.sent_at).getTime()) / 86_400_000,
    )
    const when =
      days < 1 ? "Oggi" : days === 1 ? "Da 1 giorno" : `Da ${days} giorni`
    return { when, what, urgent }
  }
  return { when: "Oggi", what, urgent }
}
