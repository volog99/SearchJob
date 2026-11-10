// Stato dell'ultimo salvataggio automatico, condiviso da tutta l'app (spec 2026-11-10 §4):
// chi salva chiama `mark`, l'indicatore accanto al modulo e la barra di stato in basso lo leggono.
import { useCallback, useSyncExternalStore } from "react"

import type { SaveState } from "./autosave"

export type SaveStatus = SaveState

type Snapshot = { status: SaveStatus; savedAt: Date | null }

let snapshot: Snapshot = { status: "idle", savedAt: null }
const listeners = new Set<() => void>()

const emit = () => {
  for (const fn of listeners) fn()
}

/** Registra lo stato: con «saved» segna anche l'ora. */
export function markSave(status: SaveStatus) {
  if (status === snapshot.status && status !== "saved") return
  snapshot = {
    status,
    savedAt: status === "saved" ? new Date() : snapshot.savedAt,
  }
  emit()
}

/** Solo per i test. */
export function resetSaveStatus() {
  snapshot = { status: "idle", savedAt: null }
  emit()
}

const subscribe = (fn: () => void) => {
  listeners.add(fn)
  return () => listeners.delete(fn)
}
const getSnapshot = () => snapshot

/** «HH:MM» nell'ora di Roma, uguale nei test e nel browser. */
export function formatTime(date: Date): string {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/Rome",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(date)
}

export function useSaveStatus() {
  const { status, savedAt } = useSyncExternalStore(
    subscribe,
    getSnapshot,
    getSnapshot,
  )
  const mark = useCallback((next: SaveStatus) => markSave(next), [])
  return { status, savedAt, mark }
}
