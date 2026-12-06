// Elenco per gruppi (G01…G16): intestazione con «fatte/totale» per colonna, una cella per voce (metà alta Carlo, metà
// bassa Capo), voci in riga. Con un filtro o una ricerca attivi i gruppi si aprono da soli.
import { ChevronDown, ChevronRight, Flag } from "lucide-react"
import { type KeyboardEvent, useState } from "react"

import type { CollaudoGroup } from "@/client"
import ItemRow from "./ItemRow"
import {
  COLUMN_LABEL,
  COLUMNS,
  type Column,
  effective,
  type Item,
  OUTCOME_LABEL,
  progress,
  type States,
} from "./model"

const OPEN_STORE = "collaudo-gruppi"

function loadOpen(): Set<string> | null {
  try {
    const saved = JSON.parse(localStorage.getItem(OPEN_STORE) ?? "null")
    return Array.isArray(saved) ? new Set(saved.map(String)) : null
  } catch {
    return null
  }
}

function moveFocus(e: KeyboardEvent<HTMLDivElement>) {
  if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return
  const rows = Array.from(
    e.currentTarget.querySelectorAll<HTMLElement>(
      "[data-testid=collaudo-voce]",
    ),
  )
  const at = rows.indexOf(document.activeElement as HTMLElement)
  const next = rows[at + (e.key === "ArrowDown" ? 1 : -1)]
  if (!next) return
  e.preventDefault()
  next.focus()
}

export default function GroupList({
  groups,
  items,
  shown,
  states,
  changed,
  filtering,
  currentId,
  own,
  onOpen,
}: {
  groups: CollaudoGroup[]
  items: Item[]
  shown: Item[]
  states: States
  changed: ReadonlySet<string>
  filtering: boolean
  currentId: string | null
  /** Colonna di questo server: «Prossimo gruppo con voci da fare» guarda questa. */
  own?: Column
  onOpen: (id: string) => void
}) {
  const ordered = [...groups].sort((a, b) => a.ordine - b.ordine)
  // finché non se ne tocca uno, è aperto solo il primo gruppo; poi si ricordano i gruppi aperti
  const [touched, setTouched] = useState<Set<string> | null>(loadOpen)
  const open = touched ?? new Set(ordered.slice(0, 1).map((g) => g.id))
  const setOpen = (next: Set<string>) => {
    setTouched(next)
    try {
      localStorage.setItem(OPEN_STORE, JSON.stringify([...next]))
    } catch {
      // senza memoria del browser i gruppi si aprono comunque, solo non si ricordano
    }
  }
  const toggle = (id: string) => {
    const next = new Set(open)
    if (!next.delete(id)) next.add(id)
    setOpen(next)
  }
  const shownIds = new Set(shown.map((i) => i.id))
  const groupOfCurrent = items.find((i) => i.id === currentId)?.g
  const [cursor, setCursor] = useState<string | null>(null)
  const nextWithTodo = () => {
    if (!own) return
    const from = ordered.findIndex((g) => g.id === (cursor ?? groupOfCurrent))
    for (let k = 1; k <= ordered.length; k++) {
      const g = ordered[(from + k + ordered.length) % ordered.length]
      if (
        items.some(
          (i) => i.g === g.id && effective(i, states, own) === "da_fare",
        )
      ) {
        setOpen(new Set(open).add(g.id))
        setCursor(g.id)
        requestAnimationFrame(() =>
          document
            .querySelector(`[data-gruppo="${g.id}"]`)
            ?.scrollIntoView?.({ block: "start" }),
        )
        return
      }
    }
  }
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: le frecce spostano il fuoco tra i pulsanti-voce
    <div data-testid="collaudo-elenco" onKeyDown={moveFocus}>
      <div className="gtools">
        <button
          type="button"
          onClick={() => setOpen(new Set(ordered.map((g) => g.id)))}
        >
          Apri tutti
        </button>
        <button type="button" onClick={() => setOpen(new Set())}>
          Chiudi tutti
        </button>
        {own && (
          <button type="button" onClick={nextWithTodo}>
            Prossimo gruppo con voci da fare
          </button>
        )}
      </div>
      {ordered.map((g) => {
        const all = items.filter((i) => i.g === g.id)
        const rows = all.filter((i) => shownIds.has(i.id))
        if (filtering && rows.length === 0) return null
        const isOpen = filtering || open.has(g.id)
        const Chevron = isOpen ? ChevronDown : ChevronRight
        return (
          <section
            key={g.id}
            className="grp"
            data-testid="collaudo-gruppo"
            data-gruppo={g.id}
          >
            <button
              type="button"
              className="gh"
              aria-expanded={isOpen}
              onClick={() => toggle(g.id)}
            >
              <Chevron aria-hidden className="ic" />
              <span className="t">
                {g.id} {g.nome}
                {g.irreversibile && (
                  <span
                    className="flag"
                    title="Invia o cancella"
                    role="img"
                    aria-label="Invia o cancella"
                  >
                    <Flag aria-hidden className="ic" />
                  </span>
                )}
              </span>
              {COLUMNS.map((c) => {
                const p = progress(all, states, c)
                return (
                  <span key={c} className="n mono" title={COLUMN_LABEL[c]}>
                    {p.done}/{p.total}
                  </span>
                )
              })}
            </button>
            <div className="cells" aria-hidden="true">
              {all.map((i) => {
                const [c, k] = COLUMNS.map((col) => effective(i, states, col))
                return (
                  <span
                    key={i.id}
                    className="cell"
                    title={`Carlo: ${OUTCOME_LABEL[c]} · Capo: ${OUTCOME_LABEL[k]}`}
                  >
                    <i className={`s-${c}`} />
                    <i className={`s-${k}`} />
                  </span>
                )
              })}
            </div>
            {isOpen &&
              rows.map((i) => (
                <ItemRow
                  key={i.id}
                  item={i}
                  states={states}
                  current={i.id === currentId}
                  changed={changed.has(i.id)}
                  onOpen={onOpen}
                />
              ))}
          </section>
        )
      })}
    </div>
  )
}
