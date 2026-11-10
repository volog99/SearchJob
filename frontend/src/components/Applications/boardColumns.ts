// Colonne della Bacheca delle candidature (spec Bacheca §2): stato → colonna e regole di spostamento.
export const COLUMNS = [
  { id: "da_preparare", title: "Da preparare" },
  { id: "inviata", title: "Inviata" },
  { id: "risposta", title: "Risposta" },
  { id: "colloquio", title: "Colloquio" },
  { id: "offerta", title: "Offerta" },
  { id: "chiusa", title: "Chiusa" },
] as const

export type ColumnId = (typeof COLUMNS)[number]["id"]
/** Stati che la correzione a mano (`PUT /applications/{id}/status`) accetta. */
export type ManualStatus =
  | "inviata"
  | "risposta"
  | "colloquio"
  | "offerta"
  | "rifiutata"
  | "ritirata"

export function columnOf(status: string): ColumnId {
  if (status === "rifiutata" || status === "ritirata") return "chiusa"
  if (["inviata", "risposta", "colloquio", "offerta"].includes(status))
    return status as ColumnId
  return "da_preparare" // preparazione, in compilazione, da confermare, serve intervento
}

/** «Da preparare» non accetta schede: lo stato a mano non torna indietro a prima dell'invio. */
export function canDrop(from: ColumnId, to: ColumnId): boolean {
  return to !== from && to !== "da_preparare"
}

/** Conferma per Offerta e Chiusa, e per ogni scheda non ancora inviata: lo stato a mano avvia il sollecito. */
export function needsConfirm(to: ColumnId, from?: ColumnId): boolean {
  return to === "offerta" || to === "chiusa" || from === "da_preparare"
}

export function statusFor(to: Exclude<ColumnId, "da_preparare">): ManualStatus {
  return to === "chiusa" ? "rifiutata" : to
}

export const columnTitle = (id: ColumnId) =>
  COLUMNS.find((c) => c.id === id)?.title ?? id
