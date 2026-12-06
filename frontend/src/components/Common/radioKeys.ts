// Frecce, Home e Fine in un gruppo di pulsanti «radio» (WAI-ARIA): si sceglie quello a cui ci si sposta.
import type { KeyboardEvent } from "react"

/** Indice di arrivo per un tasto di spostamento, o null se il tasto non sposta. */
export function nextRadioIndex(
  key: string,
  current: number,
  count: number,
): number | null {
  if (count <= 0) return null
  if (key === "ArrowRight" || key === "ArrowDown") return (current + 1) % count
  if (key === "ArrowLeft" || key === "ArrowUp")
    return (current - 1 + count) % count
  if (key === "Home") return 0
  if (key === "End") return count - 1
  return null
}

/** Gestore di tastiera di un gruppo: sposta il fuoco sul pulsante vicino e lo sceglie. */
export function radioKeyHandler(
  current: number,
  count: number,
  select: (index: number) => void,
) {
  return (e: KeyboardEvent<HTMLElement>) => {
    const next = nextRadioIndex(e.key, current, count)
    if (next === null) return
    e.preventDefault()
    const group = e.currentTarget.closest("[role=radiogroup]")
    select(next)
    group?.querySelectorAll<HTMLElement>("[role=radio]")[next]?.focus()
  }
}
