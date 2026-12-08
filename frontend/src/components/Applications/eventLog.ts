// Registro di una candidatura: dai codici del server a frasi leggibili, con gli orari nell'ora di Roma.
import { formatDateTime, looksLikeDateTime } from "../../lib/dates"

export const STATUS: Record<string, string> = {
  inviata: "Inviata",
  risposta: "Risposta",
  colloquio: "Colloquio",
  offerta: "Offerta",
  rifiutata: "Rifiutata",
  ritirata: "Ritirata",
  serve_intervento: "Serve intervento",
  preparazione: "In preparazione",
  in_compilazione: "In compilazione",
  pronta: "Da inviare",
  anteprima: "Bozza",
}

const OUTSIDE: Record<string, string> = {
  passaparola: "Passaparola",
  agenzia: "Agenzia",
  di_persona: "Di persona",
  telefono: "Telefono",
  email: "Email",
  sito: "Sito",
}

/** Canale di una candidatura fatta fuori (`fuori:passaparola`) a parole, mai il codice del server. */
export function outsideChannelLabel(channel: string): string {
  const key = channel.replace(/^fuori:/, "")
  return `Fuori · ${OUTSIDE[key] ?? key}`
}

const EVENTS: Record<string, string> = {
  colloquio_fissato: "Colloquio fissato",
  mcp: "Da Claude Desktop (MCP)",
  stato_manuale: "Stato cambiato a mano",
  sollecito_proposto: "Sollecito pronto da inviare",
  sollecito_inviato: "Sollecito inviato",
  sollecito_non_riuscito: "Sollecito non inviato",
  serve_intervento: "Serve il tuo intervento",
  in_compilazione: "Compilazione del modulo",
  invio_in_corso: "Invio in corso",
  segnali: "Segnali dell'invio",
  ricetta: "Modulo compilato dalla ricetta",
  selezionatore: "Giudizio del Selezionatore",
  esito: "Esito dell'invio",
  esito_capo: "La tua decisione sull'esito",
  inviata: "Candidatura inviata",
  pronta: "Pronta da confermare",
  anteprima: "Anteprima pronta: si invia con «Conferma»",
  anteprima_invio: "Destinatario, testo e allegati preparati",
  invio_non_riuscito: "Invio non riuscito",
  file_approvati: "File approvati",
  screenshot: "Schermata del modulo",
  richiesta_retribuzione: "Richiesta della retribuzione attuale",
  risposta_colloquio: "Risposta: invito a colloquio",
  risposta_rifiuto: "Risposta: rifiuto",
  risposta_documenti: "Risposta: richiesta di documenti",
  risposta_conferma: "Risposta: conferma di ricezione",
  risposta_altro: "Risposta dell'azienda",
  conferma_da_posta: "Confermata dalla posta",
}

/** F24: la posta ha trovato una risposta dell'azienda per una candidatura segnata a mano (data della conferma). */
export function mailConfirmation(
  events: { kind: string; created_at: string }[],
): string | null {
  return events.find((e) => e.kind === "conferma_da_posta")?.created_at ?? null
}

function label(kind: string): string {
  if (EVENTS[kind]) return EVENTS[kind]
  const words = kind.replace(/_/g, " ")
  return words.charAt(0).toUpperCase() + words.slice(1)
}

function detailText(kind: string, detail: string): string {
  if (kind === "stato_manuale") return STATUS[detail] ?? detail
  if (kind === "esito") return detail.replace(/_/g, " ")
  return looksLikeDateTime(detail) ? formatDateTime(detail) : detail
}

/** «Colloquio fissato: 14/11/2026, 10:30» invece di «colloquio_fissato: 2026-11-14T09:30:00+00:00». */
export function eventText(kind: string, detail?: string | null): string {
  return detail ? `${label(kind)}: ${detailText(kind, detail)}` : label(kind)
}

/** Il dettaglio dell'invio (§8): ricetta, segnali e giudizio del Selezionatore, ognuno dall'ultimo fatto registrato. */
export function sendFacts(
  events: { kind: string; detail?: string | null }[],
): [string, string][] {
  const rows: [string, string][] = [
    ["ricetta", "Ricetta"],
    ["segnali", "Segnali"],
    ["selezionatore", "Selezionatore"],
  ]
  return rows.flatMap(([kind, title]) => {
    const detail = [...events].reverse().find((e) => e.kind === kind)?.detail
    return detail ? [[title, detail] as [string, string]] : []
  })
}

/** I tre segnali dell'invio, uno per riga; `null` se il testo non ha la forma attesa. */
export function signalLines(
  detail: string,
): { label: string; value: string }[] | null {
  const lines: { label: string; value: string }[] = []
  for (const part of detail.split(" · ")) {
    const [, label, value] = /^(.+?) (sì|non ancora|no)$/.exec(part) ?? []
    if (!label || !value) return null
    lines.push({ label: label.charAt(0).toUpperCase() + label.slice(1), value })
  }
  return lines
}

/** «greenhouse ditta-finta, versione 2» senza l'identificativo (il nome dell'azienda è già nel dettaglio). */
export function recipeText(detail: string): string {
  const [, ats, version] = /^(\S+)(?: \S+)?, versione (\d+)$/.exec(detail) ?? []
  if (!ats) return detail
  return `Modulo ${ats === "sito" ? "del sito" : ats}, versione ${version}`
}
