// Missioni del collaudo: parole e conteggi per la vista. Stati e gruppi li calcola solo il server (spec «Stati
// della missione»): qui non si decide nulla.
import type {
  CollaudoMissionState,
  CollaudoStepState,
  CollaudoTester,
} from "@/client"
import { COLUMN_LABEL, type Column } from "./model"

export type Mission = CollaudoMissionState
export type StepStatus = CollaudoStepState["stato"]

export const GROUPS: Mission["gruppo"][] = [
  "tocca_a_te",
  "tocca_altro",
  "ferme",
  "fallite",
  "riuscite",
]

export const other = (own: Column): Column =>
  own === "capo" ? "carlo" : "capo"

export function groupLabel(group: Mission["gruppo"], own: Column): string {
  if (group === "tocca_a_te") return "Tocca a te"
  if (group === "tocca_altro")
    return own === "capo" ? "Tocca a Carlo" : "Tocca al capo"
  return { ferme: "Ferme", fallite: "Fallite", riuscite: "Riuscite" }[group]
}

export const STATUS_LABEL: Record<Mission["stato"], string> = {
  da_riprovare: "Da riprovare",
  fallita: "Fallita",
  con_difetti: "Con difetti",
  riuscita: "Riuscita",
  manca_verdetto: "Manca il verdetto",
  ferma: "Ferma",
  in_corso: "In corso",
  da_fare: "Da fare",
}

export const STEP_LABEL: Record<StepStatus, string> = {
  ok: "ok",
  difetto: "difetto",
  da_riprovare: "da riprovare",
  attesa: "in attesa",
  bloccata: "bloccata",
  saltata: "saltata",
  tolta: "tolta",
  vuoto: "da fare",
  non_presente: "non presente",
}

const ORDER: StepStatus[] = [
  "ok",
  "difetto",
  "da_riprovare",
  "attesa",
  "bloccata",
  "saltata",
  "tolta",
  "vuoto",
  "non_presente",
]

export type Part = { stato: StepStatus; n: number }

/** Composizione dei passi, nell'ordine fisso: mai un «6/6» nudo (requisito 8). */
export function parts(steps: CollaudoStepState[]): Part[] {
  return ORDER.map((stato) => ({
    stato,
    n: steps.filter((s) => s.stato === stato).length,
  })).filter((p) => p.n > 0)
}

export const composition = (steps: CollaudoStepState[]): string =>
  parts(steps)
    .map((p) => `${p.n} ${STEP_LABEL[p.stato]}`)
    .join(" · ") || "nessun passo"

/** Colonne che hanno passi in questa missione, la mia per prima. */
export const columnsOf = (m: Mission, own: Column): Column[] =>
  [own, other(own)].filter((c) => m.passi.some((s) => s.colonna === c))

/** Missione con passi di tutte e due le colonne: solo lì si dice di chi è un difetto (requisito 15). */
export const isMixed = (m: Mission): boolean =>
  new Set(m.passi.map((s) => s.colonna)).size > 1

/** Missione fatta in due: si dice sempre chi fa il passo. */
export const isShared = (m: Mission): boolean =>
  isMixed(m) || m.colonne.filter((t) => t.giudica).length > 1

export const ownerLabel = (
  m: Mission,
  column: Column,
  own: Column,
): string | null =>
  !isMixed(m) ? null : column === own ? "Tuo" : `di ${COLUMN_LABEL[column]}`

export const whoLabel = (m: Mission, own: Column): string => {
  const judges = m.colonne.filter((t) => t.giudica).map((t) => t.colonna)
  if (judges.length > 1) return "Capo e Carlo"
  if (judges[0] === own) return "Solo tu"
  return `Solo ${COLUMN_LABEL[judges[0] ?? other(own)]}`
}

export const tester = (
  m: Mission,
  column: Column,
): CollaudoTester | undefined => m.colonne.find((t) => t.colonna === column)

/** Il verdetto che la colonna deve ancora dare (mancante o superato), con tutti i passi segnati. */
export const verdictDue = (m: Mission, own: Column): boolean => {
  const mine = tester(m, own)
  return m.stato === "manca_verdetto" && !!mine?.giudica && !mine.valido
}

/** Dove si apre la missione: il mio passo di turno; senza, il verdetto o il primo passo non fatto. */
export function defaultSelection(m: Mission, own: Column): number | "verdetto" {
  const turn = m.passi.findIndex((s) => s.colonna === own && s.di_turno)
  if (turn >= 0) return turn
  const open = m.passi.findIndex((s) => !s.fatto && s.stato !== "non_presente")
  if (m.stato === "riuscita" || m.stato === "fallita" || open < 0)
    return "verdetto"
  return open
}

/** Riga sotto il titolo nell'elenco: la prossima cosa da fare, in parole. */
export function nextText(
  m: Mission,
  own: Column,
  daRiavviare: number[] = [],
): string {
  const total = m.passi.length
  const turn = m.passi.findIndex((s) => s.colonna === own && s.di_turno)
  if (turn >= 0) {
    if (m.passi[turn].stato === "da_riprovare")
      return `Riprova ${m.passi[turn].voce}`
    return `Passo ${turn + 1} di ${total}`
  }
  if (verdictDue(m, own)) return "Il tuo verdetto"
  if (m.stato === "riuscita") return `${total} passi, verdetto dato`
  // da riprovare senza un turno nella sua colonna: la correzione non gira ancora, la porta qui Carlo
  const stale = m.passi.filter(
    (s) =>
      s.stato === "da_riprovare" &&
      !m.passi.some((t) => t.colonna === s.colonna && t.di_turno),
  )
  if (stale.length > 0 && stale.every((s) => daRiavviare.includes(s.pr ?? 0)))
    return "Già aggiornato: riavvia"
  if (stale.length > 0)
    return own === "capo" ? "Carlo · aggiorna e riavvia" : "Aggiorna e riavvia"
  const them = COLUMN_LABEL[other(own)]
  if (verdictDue(m, other(own))) return `${them} · verdetto da dare`
  const theirs = m.passi.findIndex((s) => s.colonna !== own && s.di_turno)
  if (theirs >= 0) return `${them} · passo ${theirs + 1} di ${total}`
  return `${total} ${total === 1 ? "passo" : "passi"}`
}
