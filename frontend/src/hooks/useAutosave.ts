// Salvataggio automatico di un campo di testo (schema di Notes/useNoteSync.ts).
// Alla chiusura del componente invia subito ciò che è ancora in attesa (regola 63).
import { useEffect, useRef, useState } from "react"

import { createAutosaver, type SaveState } from "./autosave"

export default function useAutosave(
  save: (value: string) => Promise<unknown>,
  delay = 1000,
) {
  const saveRef = useRef(save) // sempre l'ultima funzione, senza ricreare il salvatore
  saveRef.current = save
  const [state, setState] = useState<SaveState>("idle")
  const [saver] = useState(() =>
    createAutosaver((value) => saveRef.current(value), setState, delay),
  )
  useEffect(() => () => saver.flush(), [saver])
  return {
    state,
    change: saver.change,
    flush: saver.flush,
    cancel: saver.cancel,
  }
}
