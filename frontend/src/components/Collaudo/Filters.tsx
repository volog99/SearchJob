// Ricerca e menu «Filtri · N»: esito, colonna, «Esce dal PC», «cambiate dal giro precedente». Si combinano.
import { ChevronDown, Filter, Search } from "lucide-react"
import { type RefObject, useState } from "react"

import {
  activeCount,
  COLUMN_LABEL,
  COLUMNS,
  FILTER_LABEL,
  type Filters as FilterState,
  NO_FILTERS,
  OUTCOME_FILTERS,
} from "./model"

export default function Filters({
  value,
  onChange,
  searchRef,
}: {
  value: FilterState
  onChange: (f: FilterState) => void
  searchRef: RefObject<HTMLInputElement | null>
}) {
  const [open, setOpen] = useState(false)
  const n = activeCount(value)
  const set = (patch: Partial<FilterState>) => onChange({ ...value, ...patch })
  return (
    <>
      <div className="tools">
        <label className="search">
          <Search aria-hidden className="ic" />
          <input
            ref={searchRef}
            value={value.q}
            placeholder="Cerca id, pagina, elemento, passi, note…"
            aria-label="Cerca"
            onChange={(e) => set({ q: e.target.value })}
            onKeyDown={(e) => {
              if (e.key === "Escape" && value.q) set({ q: "" })
            }}
          />
          <span className="k" aria-hidden="true">
            /
          </span>
        </label>
        <button
          type="button"
          className="fbtn"
          aria-expanded={open}
          aria-controls="collaudo-filtri"
          onClick={() => setOpen(!open)}
        >
          <Filter aria-hidden className="ic" />
          {n ? `Filtri · ${n}` : "Filtri"}
          <ChevronDown aria-hidden className="ic" />
        </button>
      </div>
      {open && (
        // biome-ignore lint/a11y/noStaticElementInteractions: Esc chiude il menu; i comandi dentro sono pulsanti
        <div
          className="menu"
          id="collaudo-filtri"
          onKeyDown={(e) => e.key === "Escape" && setOpen(false)}
        >
          <fieldset className="fs">
            <legend className="ml2">Esito</legend>
            <div className="chips">
              {OUTCOME_FILTERS.map((o) => (
                <button
                  key={o}
                  type="button"
                  className="chip"
                  aria-pressed={value.esito === o}
                  onClick={() => set({ esito: o })}
                >
                  {FILTER_LABEL[o]}
                </button>
              ))}
            </div>
          </fieldset>
          <fieldset className="fs">
            <legend className="ml2">Colonna</legend>
            <div className="chips">
              {(["tutte", ...COLUMNS] as const).map((c) => (
                <button
                  key={c}
                  type="button"
                  className="chip"
                  aria-pressed={value.colonna === c}
                  onClick={() => set({ colonna: c })}
                >
                  {c === "tutte" ? "Tutte e due" : COLUMN_LABEL[c]}
                </button>
              ))}
            </div>
          </fieldset>
          <label className="chk">
            <input
              type="checkbox"
              checked={value.esce}
              onChange={(e) => set({ esce: e.target.checked })}
            />
            <span>
              Esce dal PC <small>INVIO, CANC, AI cloud, rete</small>
            </span>
          </label>
          <label className="chk">
            <input
              type="checkbox"
              checked={value.cambiate}
              onChange={(e) => set({ cambiate: e.target.checked })}
            />
            <span>Cambiate dal giro precedente</span>
          </label>
          <div className="mf">
            <span>Fatte = ok, difetto, saltata, tolta</span>
            <button
              type="button"
              className="linkb"
              onClick={() => onChange({ ...NO_FILTERS, q: value.q })}
            >
              Azzera
            </button>
          </div>
        </div>
      )}
    </>
  )
}
