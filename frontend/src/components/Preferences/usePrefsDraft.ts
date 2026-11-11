// Bozza delle Preferenze con salvataggio automatico (piano M6): si salva da sola dopo una
// pausa; «Annulla modifiche» torna all'ultimo stato salvato dal server, senza chiamarlo.
import { useEffect, useRef, useState } from "react"

import useAutosave from "@/hooks/useAutosave"
import { keepDraft } from "@/lib/drafts"

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)

export default function usePrefsDraft<T extends object>({
  initial,
  save,
  delay = 800,
}: {
  initial: T
  save: (value: T) => Promise<unknown>
  delay?: number
}) {
  const [prefs, setPrefs] = useState<T>(initial)
  const [blocked, setBlocked] = useState(false)
  const base = useRef(initial) // ultimo stato confermato dal server (o letto all'apertura)
  const current = useRef(prefs)
  current.current = prefs
  const auto = useAutosave(async (json) => {
    const value = JSON.parse(json) as T
    await save(value)
    base.current = value
  }, delay)
  useEffect(() => {
    // una rilettura non cancella ciò che si sta scrivendo (F3): si segue il server solo a bozza pulita
    setPrefs(keepDraft(current.current, base.current, initial, same))
    base.current = initial
  }, [initial])
  const set = (patch: Partial<T>, opts: { blocked?: boolean } = {}) => {
    const next = { ...prefs, ...patch }
    setPrefs(next)
    setBlocked(Boolean(opts.blocked))
    if (!opts.blocked) auto.change(JSON.stringify(next)) // campo bloccato: non si salva
  }
  const discard = () => {
    auto.cancel()
    setBlocked(false)
    setPrefs(base.current)
  }
  const replace = (next: T) => {
    setBlocked(false)
    setPrefs(next)
    auto.change(JSON.stringify(next))
    auto.flush() // subito, senza aspettare la pausa (es. «Azzera tutto»)
  }
  return {
    prefs,
    set,
    discard,
    replace,
    blocked,
    dirty: !same(prefs, base.current),
    state: auto.state,
    retry: () => auto.change(JSON.stringify(prefs)),
  }
}
