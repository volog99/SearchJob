// Salvataggio automatico di un testo: dopo una pausa, uno alla volta (regole 62–63).
// «saved» arriva solo dopo la risposta del server; in errore il testo resta in attesa.
export type SaveState = "idle" | "saving" | "saved" | "error"

export function createAutosaver(
  save: (value: string) => Promise<unknown>,
  onState: (state: SaveState) => void,
  delay = 1000,
) {
  let pending: string | null = null
  let inFlight = false
  let timer: ReturnType<typeof setTimeout> | undefined

  const run = () => {
    if (inFlight || pending === null) return
    const value = pending
    pending = null
    inFlight = true
    save(value).then(
      () => {
        inFlight = false
        if (pending !== null) run()
        else onState("saved")
      },
      () => {
        inFlight = false
        if (pending === null) pending = value // il testo più nuovo vince
        onState("error")
      },
    )
  }

  const flush = () => {
    clearTimeout(timer)
    run()
  }

  const change = (value: string) => {
    pending = value
    onState("saving")
    clearTimeout(timer)
    timer = setTimeout(run, delay)
  }

  // scarta ciò che è in attesa (es. «Annulla modifiche»): niente invio, stato di nuovo inattivo
  const cancel = () => {
    clearTimeout(timer)
    pending = null
    if (!inFlight) onState("idle")
  }

  return { change, flush, cancel }
}
