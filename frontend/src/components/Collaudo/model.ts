// Finestra del collaudo (spec 2026-12-05-finestra-collaudo): esiti, avanzamento e filtri. Nessun accesso alla rete.
import type { CollaudoAttempt, CollaudoItem, CollaudoItemState } from "@/client"

export type Column = CollaudoAttempt["colonna"]
export type Outcome = CollaudoAttempt["esito"] | "da_fare"
export type Item = CollaudoItem
export type States = Record<string, CollaudoItemState | undefined>

export const COLUMNS: Column[] = ["carlo", "capo"]
export const COLUMN_LABEL: Record<Column, string> = {
  carlo: "Carlo",
  capo: "Capo",
}

/** «Fatta» = ok, difetto, saltata o tolta; in attesa, bloccata e da fare contano come da fare. */
export const isDone = (o: Outcome): boolean =>
  o === "ok" || o === "difetto" || o === "saltata" || o === "tolta"

export const outcomeOf = (
  states: States,
  id: string,
  column: Column,
): Outcome => states[id]?.[column]?.esito ?? "da_fare"

/** Esito mostrato: una voce tolta dal repo vale «tolta» in tutte e due le colonne. */
export const effective = (
  item: Item,
  states: States,
  column: Column,
): Outcome => (item.tolta ? "tolta" : outcomeOf(states, item.id, column))

export type Progress = {
  done: number
  total: number
  defects: number
  waiting: number
}

export function progress(
  items: Item[],
  states: States,
  column: Column,
): Progress {
  const p: Progress = { done: 0, total: items.length, defects: 0, waiting: 0 }
  for (const item of items) {
    const o = effective(item, states, column)
    if (isDone(o)) p.done += 1
    if (o === "difetto") p.defects += 1
    if (o === "attesa" || o === "bloccata") p.waiting += 1
  }
  return p
}

/** Esce dal PC: invia, cancella, usa l'AI cloud o la rete. */
export const leavesPc = (item: Item) =>
  item.esterno === "INVIO" ||
  item.esterno === "CANC" ||
  item.esterno === "AI-cloud" ||
  item.esterno === "rete"

export const OUTCOME_FILTERS = [
  "tutte",
  "da_fare",
  "fatte",
  "difetto",
  "attesa",
  "bloccata",
  "saltata",
] as const
export type OutcomeFilter = (typeof OUTCOME_FILTERS)[number]

export type Filters = {
  q: string
  esito: OutcomeFilter
  colonna: Column | "tutte"
  esce: boolean
  cambiate: boolean
}
export const NO_FILTERS: Filters = {
  q: "",
  esito: "tutte",
  colonna: "tutte",
  esce: false,
  cambiate: false,
}

/** Filtri del menu attivi (la ricerca non conta: ha il suo campo). */
export const activeCount = (f: Filters) =>
  Number(f.esito !== "tutte") +
  Number(f.colonna !== "tutte") +
  Number(f.esce) +
  Number(f.cambiate)

const fits = (o: Outcome, wanted: OutcomeFilter) => {
  if (wanted === "tutte") return true
  if (wanted === "fatte") return isDone(o)
  if (wanted === "da_fare") return o === "da_fare"
  return o === wanted
}

function haystack(item: Item, states: States): string {
  const s = states[item.id]
  const notes = COLUMNS.map((c) => s?.[c]?.nota ?? "")
  return [
    item.id,
    item.pagina,
    item.elemento,
    ...item.passi,
    item.noti,
    ...notes,
  ]
    .join("\n")
    .toLowerCase()
}

/** Voci che passano tutti i filtri, nell'ordine ricevuto. `changed`: id cambiati dal giro precedente. */
export function applyFilters(
  items: Item[],
  states: States,
  f: Filters,
  changed: ReadonlySet<string> = new Set(),
): Item[] {
  const q = f.q.trim().toLowerCase()
  return items.filter((item) => {
    if (q && !haystack(item, states).includes(q)) return false
    if (f.esce && !leavesPc(item)) return false
    if (f.cambiate && !changed.has(item.id)) return false
    const cols = f.colonna === "tutte" ? COLUMNS : [f.colonna]
    return cols.some((c) => fits(effective(item, states, c), f.esito))
  })
}

/** Id nuovi o diversi rispetto al giro precedente (senza giro precedente: nessuno). */
export function changedIds(
  items: Item[],
  previous: Item[] | undefined,
): Set<string> {
  if (!previous) return new Set()
  const before = new Map(previous.map((i) => [i.id, JSON.stringify(i)]))
  return new Set(
    items
      .filter((i) => before.get(i.id) !== JSON.stringify(i))
      .map((i) => i.id),
  )
}

/** Tiene la prova con il numero più alto per (voce, colonna): un evento ripetuto o in ritardo non fa tornare indietro. */
export function applyAttempt(states: States, a: CollaudoAttempt): States {
  const current = states[a.voce]
  const old = current?.[a.colonna]
  if (old && old.prova > a.prova) return states
  return {
    ...states,
    [a.voce]: { ...(current ?? { voce: a.voce }), [a.colonna]: a },
  }
}

export const toStates = (list: CollaudoItemState[]): States =>
  Object.fromEntries(list.map((s) => [s.voce, s]))

export const OUTCOME_LABEL: Record<Outcome, string> = {
  ok: "Ok",
  difetto: "Difetto",
  attesa: "In attesa",
  bloccata: "Bloccata",
  saltata: "Saltata",
  tolta: "Tolta",
  da_fare: "Da fare",
}
export const OUTCOME_SHORT: Record<Outcome, string> = {
  ok: "ok",
  difetto: "difetto",
  attesa: "attesa",
  bloccata: "bloccata",
  saltata: "saltata",
  tolta: "tolta",
  da_fare: "da fare",
}

export const SEVERITIES = ["banale", "medio", "grave", "critico"] as const
export const CAUSES = ["app", "prova", "ambiente"] as const
export const FILTER_LABEL: Record<OutcomeFilter, string> = {
  tutte: "Tutte",
  da_fare: "Da fare",
  fatte: "Fatte",
  difetto: "Difetti",
  attesa: "In attesa",
  bloccata: "Bloccate",
  saltata: "Saltate",
}

/** Frase breve «05 dic, 14:32» nell'ora di Roma. */
export function whenText(iso: string): string {
  return new Intl.DateTimeFormat("it-IT", {
    timeZone: "Europe/Rome",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(new Date(iso))
}

/** Durata della prova, es. «2 min» o «40 s». */
export function durationText(start: string, end: string): string {
  const s = Math.max(
    0,
    Math.round((Date.parse(end) - Date.parse(start)) / 1000),
  )
  return s < 90 ? `${s} s` : `${Math.round(s / 60)} min`
}

/** Immagine incollata: solo i file immagine contano, il testo si ignora. Oltre 10 MB serve un messaggio. */
export const MAX_SHOT_BYTES = 10 * 1024 * 1024
export const imagesOf = (data: DataTransfer | null): File[] =>
  data ? Array.from(data.files).filter((f) => f.type.startsWith("image/")) : []
export const checkShot = (file: File): string | null =>
  file.size > MAX_SHOT_BYTES
    ? "L'immagine supera i 10 MB: riduci lo screenshot e riprova."
    : null

const SHOT_TYPES = ["image/png", "image/jpeg", "image/webp"]
/** Come `checkShot`, ma prima controlla il tipo: il server accetta solo PNG, JPEG e WebP. */
export const checkShotFile = (file: File): string | null =>
  !SHOT_TYPES.includes(file.type)
    ? `«${file.name}» non è un PNG, un JPEG o un WebP: scartato.`
    : checkShot(file)

/** Lettera della gravità nelle righe dell'elenco (il nome intero sta nel tooltip). */
export const SEVERITY_LETTER: Record<(typeof SEVERITIES)[number], string> = {
  banale: "B",
  medio: "M",
  grave: "G",
  critico: "C",
}

/** Gravità e titolo del difetto più recente della voce (le due colonne), se ce n'è uno. */
export function defectOf(
  states: States,
  id: string,
): { gravita: string | null; titolo: string | null } | null {
  const found = COLUMNS.map((c) => states[id]?.[c])
    .filter((a) => a?.esito === "difetto")
    .sort((a, b) => (b?.prova ?? 0) - (a?.prova ?? 0))[0]
  if (!found) return null
  return {
    gravita: found.difetto?.gravita ?? null,
    titolo: found.difetto?.titolo ?? null,
  }
}

/** Voci ancora da fare nella colonna indicata. */
export const todoCount = (items: Item[], states: States, column: Column) =>
  items.filter((i) => effective(i, states, column) === "da_fare").length

/** Voci con un difetto in almeno una colonna. */
export const defectCount = (items: Item[], states: States) =>
  items.filter((i) =>
    COLUMNS.some((c) => effective(i, states, c) === "difetto"),
  ).length

/** Frase che dice quali filtri svuotano l'elenco (per lo stato vuoto). */
export function describeFilters(f: Filters): string {
  const parts: string[] = []
  if (f.q.trim()) parts.push(`ricerca «${f.q.trim()}»`)
  if (f.esito !== "tutte") parts.push(`esito «${FILTER_LABEL[f.esito]}»`)
  if (f.colonna !== "tutte") parts.push(`colonna ${COLUMN_LABEL[f.colonna]}`)
  if (f.esce) parts.push("«Esce dal PC»")
  if (f.cambiate) parts.push("«Cambiate dal giro precedente»")
  return parts.join(", ")
}
