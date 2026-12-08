// Testata dell'elenco: giro (con i giri passati in sola lettura), avanzamento per colonna, difetti e attese.
import { ChevronDown, Pause, Plus, X } from "lucide-react"
import { type ReactNode, useState } from "react"

import type { CollaudoRound } from "@/client"
import {
  COLUMN_LABEL,
  COLUMNS,
  type Column,
  type Item,
  type OutcomeFilter,
  progress,
  type States,
} from "./model"

export default function RoundHeader({
  rounds,
  viewing,
  current,
  items,
  states,
  onPick,
  onNewRound,
  busy,
  readOnly,
  own,
  onShortcut,
  children,
}: {
  rounds: CollaudoRound[]
  viewing: CollaudoRound | null
  current: number | null
  items: Item[]
  states: States
  onPick: (n: number) => void
  onNewRound: () => void
  busy: boolean
  /** Colonna di questo server: «Da fare (mia colonna)». */
  own: Column
  /** Scorciatoia dai conteggi: filtra per colonna ed esito. */
  onShortcut: (column: Column, esito: OutcomeFilter) => void
  readOnly: boolean
  children: ReactNode
}) {
  const [confirm, setConfirm] = useState(false)
  return (
    <div className="top">
      <div className="giro">
        <span className="colh">Avanzamento delle voci</span>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          {viewing && (
            <label className="sel">
              <span className="sr">Giro</span>
              <select
                aria-label="Giro"
                value={viewing.numero}
                onChange={(e) => onPick(Number(e.target.value))}
              >
                {[...rounds]
                  .sort((a, b) => b.numero - a.numero)
                  .map((r) => (
                    <option key={r.numero} value={r.numero}>
                      Giro {r.numero} · v. {r.versione.slice(0, 7)}
                      {r.numero === current ? "" : " (sola lettura)"}
                    </option>
                  ))}
              </select>
              <ChevronDown aria-hidden className="ic" />
            </label>
          )}
          {!confirm && (
            <button
              type="button"
              className="btn"
              disabled={busy}
              onClick={() => setConfirm(true)}
            >
              <Plus aria-hidden className="ic" />
              Nuovo giro
            </button>
          )}
        </div>
      </div>
      {confirm && (
        <div role="alertdialog" aria-label="Nuovo giro" className="sumline">
          <span>
            Apro un giro nuovo sulle voci di questa versione? Quello di ora
            resta leggibile.
          </span>
          <button
            type="button"
            className="btn p"
            disabled={busy}
            onClick={() => {
              setConfirm(false)
              onNewRound()
            }}
          >
            Apri il giro
          </button>
          <button
            type="button"
            className="btn g"
            onClick={() => setConfirm(false)}
          >
            Annulla
          </button>
        </div>
      )}
      {viewing && readOnly && (
        <p className="hint" role="status">
          Giro passato: solo lettura.
        </p>
      )}
      {viewing &&
        COLUMNS.map((c) => {
          const p = progress(items, states, c)
          const pct = p.total ? (p.done / p.total) * 100 : 0
          return (
            <div
              key={c}
              className="prog"
              data-testid={`collaudo-avanzamento-${c}`}
            >
              <span>{COLUMN_LABEL[c]}</span>
              <span
                className="bar"
                role="progressbar"
                aria-label={`Avanzamento ${COLUMN_LABEL[c]}`}
                aria-valuemin={0}
                aria-valuemax={p.total}
                aria-valuenow={p.done}
              >
                <i style={{ width: `${pct}%` }} />
              </span>
              <span className="tal">
                <span className="num">
                  {p.done}/{p.total}
                </span>
                <button
                  type="button"
                  className="e linkb"
                  aria-label={`Mostra i difetti di ${COLUMN_LABEL[c]}: ${p.defects}`}
                  onClick={() => onShortcut(c, "difetto")}
                >
                  <X aria-hidden className="ic" /> {p.defects} difetti
                </button>
                <button
                  type="button"
                  className="w linkb"
                  aria-label={`Mostra le voci in attesa di ${COLUMN_LABEL[c]}: ${p.waiting}`}
                  onClick={() => onShortcut(c, "attesa")}
                >
                  <Pause aria-hidden className="ic" /> {p.waiting}
                </button>
              </span>
            </div>
          )
        })}
      {viewing && !readOnly && (
        <button
          type="button"
          className="btn"
          style={{ width: "max-content" }}
          onClick={() => onShortcut(own, "da_fare")}
        >
          Da fare ({COLUMN_LABEL[own]}, la mia colonna)
        </button>
      )}
      {children}
    </div>
  )
}
