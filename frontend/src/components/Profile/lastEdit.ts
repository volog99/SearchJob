// «Ultima modifica alle 14:32: attestato. · Annulla» (prototipo, Scelta 13): resta a schermo finché non si fa un'altra
// modifica o non la si annulla, a differenza dell'avviso a tempo, che chi usa la tastiera non fa in tempo a raggiungere.
import { useSyncExternalStore } from "react"

export type LastEdit = {
  at: Date
  label: string
  undo?: () => Promise<void>
}

let last: LastEdit | null = null
const listeners = new Set<() => void>()
const emit = () => {
  for (const l of listeners) l()
}

export const getLastEdit = () => last
export function setLastEdit(edit: LastEdit) {
  last = edit
  emit()
}
export function clearLastEdit() {
  last = null
  emit()
}

export function useLastEdit() {
  return useSyncExternalStore((l) => {
    listeners.add(l)
    return () => listeners.delete(l)
  }, getLastEdit)
}

export function lastEditLine({ at, label }: Pick<LastEdit, "at" | "label">) {
  const hh = String(at.getHours()).padStart(2, "0")
  const mm = String(at.getMinutes()).padStart(2, "0")
  return `Ultima modifica alle ${hh}:${mm}: ${label}.`
}
