// Una riga dell'elenco: id, elemento, numero della PR del difetto e i due esiti (icona e parola, mai solo colore).
import { Ban, Check, Minus, Pause, SkipForward, Trash2, X } from "lucide-react"
import type { ComponentType } from "react"

import {
  COLUMN_LABEL,
  COLUMNS,
  type Column,
  defectOf,
  effective,
  type Item,
  OUTCOME_LABEL,
  OUTCOME_SHORT,
  type Outcome,
  SEVERITIES,
  SEVERITY_LETTER,
  type States,
} from "./model"

const ICON: Record<Outcome, ComponentType<{ className?: string }>> = {
  ok: Check,
  difetto: X,
  attesa: Pause,
  bloccata: Ban,
  saltata: SkipForward,
  tolta: Trash2,
  da_fare: Minus,
}

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

export function OutcomeMark({
  outcome,
  who,
  long = false,
}: {
  outcome: Outcome
  who?: Column
  long?: boolean
}) {
  const Icon = ICON[outcome]
  const label = (long ? OUTCOME_LABEL : OUTCOME_SHORT)[outcome]
  return (
    <span
      className={`st ${outcome}`}
      title={
        who ? `${COLUMN_LABEL[who]}: ${OUTCOME_LABEL[outcome]}` : undefined
      }
    >
      <Icon aria-hidden className="ic" />
      <span className="w">{label}</span>
    </span>
  )
}

/** Numero della PR del difetto più recente, se c'è. */
export function prOf(states: States, id: string): number | null {
  for (const c of COLUMNS) {
    const a = states[id]?.[c]
    if (a?.esito === "difetto" && a.difetto?.pr) return a.difetto.pr
  }
  return null
}

export default function ItemRow({
  item,
  states,
  current,
  changed,
  onOpen,
}: {
  item: Item
  states: States
  current: boolean
  changed: boolean
  onOpen: (id: string) => void
}) {
  const pr = prOf(states, item.id)
  const dif = defectOf(states, item.id)
  const sev = SEVERITIES.find((x) => x === dif?.gravita)
  return (
    <button
      type="button"
      data-testid="collaudo-voce"
      data-id={item.id}
      className={`row${current ? " cur" : ""}${item.tolta ? " gone" : ""}`}
      aria-label={`${item.id} ${item.elemento}`}
      onClick={() => onOpen(item.id)}
    >
      <span className="id">{item.id}</span>
      <span className="el">
        {item.elemento}
        {(item.esterno === "INVIO" || item.esterno === "CANC") && (
          <span className="out">{item.esterno}</span>
        )}
        {dif && (
          <span
            className="dif"
            title={`${sev ? `${cap(sev)}: ` : ""}${dif.titolo ?? "difetto senza titolo"}`}
          >
            {sev && <b>{SEVERITY_LETTER[sev]}</b>}
            {dif.titolo}
          </span>
        )}
        {changed && (
          <span className="chg" title="Cambiata dal giro precedente">
            cambiata
          </span>
        )}
      </span>
      <span className="pr mono">{pr ? `#${pr}` : ""}</span>
      {COLUMNS.map((c) => (
        <OutcomeMark key={c} who={c} outcome={effective(item, states, c)} />
      ))}
    </button>
  )
}
