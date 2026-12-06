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
  defectCount,
  effective,
  type Item,
  OUTCOME_LABEL,
  progress,
  type States,
} from "./model"

const OPEN_STORE = "collaudo-gruppi"

/** Gruppi aperti ricordati: solo quelli che esistono ancora; se non ne resta nessuno, come la prima volta. */
export function loadOpen(known: string[]): Set<string> | null {
  try {
    const saved = JSON.parse(localStorage.getItem(OPEN_STORE) ?? "null")
    if (!Array.isArray(saved)) return null
    const kept = saved.map(String).filter((id) => known.includes(id))
    return kept.length ? new Set(kept) : null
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
  const [touched, setTouched] = useState<Set<string> | null>(() =>
    loadOpen(ordered.map((g) => g.id)),
  )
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
  // il gruppo dell'ultimo salto vale finché non si apre un'altra voce
  const [jump, setJump] = useState<{ g: string; from: string | null } | null>(
    null,
  )
  const cursor = jump && jump.from === currentId ? jump.g : null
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
        setJump({ g: g.id, from: currentId })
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
        const defects = defectCount(all, states)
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
                {defects > 0 && (
                  <span
                    className="dn mono"
                    title={`${defects} con difetto`}
                    role="img"
                    aria-label={`${defects} con difetto`}
                  >
                    {defects}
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
            <div className="cells">
              {all.map((i) => {
                const [c, k] = COLUMNS.map((col) => effective(i, states, col))
                const esiti = `Carlo: ${OUTCOME_LABEL[c]} · Capo: ${OUTCOME_LABEL[k]}`
                return (
                  <button
                    type="button"
                    key={i.id}
                    className="cell"
                    tabIndex={-1}
                    title={esiti}
                    aria-label={`${i.id} ${i.elemento}: ${esiti}`}
                    onClick={() => onOpen(i.id)}
                  >
                    <i className={`s-${c}`} />
                    <i className={`s-${k}`} />
                  </button>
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
