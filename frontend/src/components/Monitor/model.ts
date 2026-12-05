// Voci del flusso del monitor → gruppi per attività con dentro le righe. Solo funzioni pure.
import type { MonitorEntry } from "@/client"

export type MonitorEvent = MonitorEntry["event"]
export type Row = {
  id: string
  seq: number // numero dell'ultima voce applicata: una ripetuta non riporta indietro la riga
  at: string // ora della prima voce (inizio)
  phase: MonitorEntry["phase"]
  event: MonitorEvent
}
export type Group = { id: string; at: string; head: Row | null; rows: Row[] }
export type State = { groups: Group[] }
export type Filter = "tutto" | "ai" | "fonti" | "errori"
export type Status = {
  kind: "running" | "ok" | "warn" | "error"
  word: string
}

export const EMPTY: State = { groups: [] }
export const MAX_ROWS = 500 // come il buffer del server

const size = (g: Group) => g.rows.length + (g.head ? 1 : 0)

/** Toglie le righe più vecchie oltre il tetto; un gruppo rimasto senza nulla sparisce. */
function trim(groups: Group[]): Group[] {
  let extra = groups.reduce((n, g) => n + size(g), 0) - MAX_ROWS
  const out = [...groups]
  while (extra > 0) {
    const first = out[0]
    if (first.rows.length > 1 || (first.rows.length === 1 && first.head))
      out[0] = { ...first, rows: first.rows.slice(1) }
    else out.shift()
    extra -= 1
  }
  return out
}

export function reduce(state: State, entry: MonitorEntry | "azzera"): State {
  if (entry === "azzera") return EMPTY
  const groupId = entry.activity_id ?? entry.row_id
  const isHead =
    entry.event.type === "attivita" && entry.row_id === entry.activity_id
  const index = state.groups.findIndex((g) => g.id === groupId)
  const group: Group = state.groups[index] ?? {
    id: groupId,
    at: entry.at,
    head: null,
    rows: [],
  }
  const old = isHead
    ? group.head
    : group.rows.find((r) => r.id === entry.row_id)
  const seq = Number(entry.id.split(":")[1])
  if (old && seq <= old.seq) return state
  const row: Row = {
    id: entry.row_id,
    seq,
    at: old?.at ?? entry.at,
    phase: entry.phase,
    event: entry.event,
  }
  const next: Group = isHead
    ? { ...group, head: row }
    : {
        ...group,
        rows: old
          ? group.rows.map((r) => (r === old ? row : r))
          : [...group.rows, row],
      }
  const groups = [...state.groups]
  if (index < 0) groups.push(next)
  else groups[index] = next
  return { groups: trim(groups) }
}

const WORDS: Record<string, Status> = {
  in_corso: { kind: "running", word: "in corso" },
  ok: { kind: "ok", word: "fatto" },
  fatto: { kind: "ok", word: "fatto" },
  errore: { kind: "error", word: "errore" },
  riprova: { kind: "warn", word: "riprova" },
  rimandata: { kind: "warn", word: "rimandata" },
  da_configurare: { kind: "warn", word: "da configurare" },
  da_aggiornare: { kind: "warn", word: "da aggiornare" },
  parziale: { kind: "warn", word: "parziale" },
}

/** Esito da mostrare con icona e parola; `null` per le voci senza esito (documento, link, affinità). */
export function statusOf(event: MonitorEvent): Status | null {
  switch (event.type) {
    case "attivita":
      return WORDS[event.status ?? "in_corso"]
    case "ai":
    case "verifica":
    case "fonte":
    case "scoperta":
    case "aziende":
    case "import":
    case "ripiego":
      return WORDS[event.outcome ?? "in_corso"]
    case "ai_salto":
      return { kind: "warn", word: "saltato" }
    case "ai_non_usata": // nessun modello usato: il lavoro può finire «fatto», l'errore si vede qui
    case "errore_server":
      return WORDS.errore
    default:
      return null
  }
}

export const isRunning = (row: Row) =>
  row.phase !== "fine" && statusOf(row.event)?.kind === "running"

const isError = (row: Row) =>
  statusOf(row.event)?.kind === "error" ||
  ("failure" in row.event && !!row.event.failure)

const TYPES: Record<"ai" | "fonti", MonitorEvent["type"][]> = {
  ai: ["ai", "ai_salto", "ai_non_usata", "verifica"],
  fonti: ["fonte", "ripiego", "scoperta", "aziende", "link"],
}

export function visibleRows(group: Group, filter: Filter): Row[] {
  if (filter === "tutto") return group.rows
  if (filter === "errori") return group.rows.filter(isError)
  return group.rows.filter((r) => TYPES[filter].includes(r.event.type))
}

export function matches(group: Group, filter: Filter): boolean {
  if (filter === "tutto" || visibleRows(group, filter).length > 0) return true
  return filter === "errori" && !!group.head && isError(group.head)
}
