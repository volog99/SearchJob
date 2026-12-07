// «Impara un sito» (F56): un solo hook per la finestra. Controlla lo stato (GET con `after`), unisce le righe del
// diario per numero e offre i comandi. Nessun dato della finestra va in localStorage.
import { useQueryClient } from "@tanstack/react-query"
import { useCallback, useEffect, useRef, useState } from "react"

import {
  type LearnCorrectIn,
  type LearnEventOut,
  type LearnOut,
  SourcesService,
} from "@/client"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import { mergeEvents, nextDelay } from "./learnState"

const RETRIES = [500, 1000, 2000] // attese crescenti prima di dire che non si legge
const SLOW = 15000

const statusOf = (e: unknown): number | undefined =>
  (e as { response?: { status?: number } }).response?.status

export type Learning = ReturnType<typeof useSiteLearning>

export function useSiteLearning(sourceId: string, enabled: boolean) {
  const queryClient = useQueryClient()
  const [state, setState] = useState<LearnOut | null>(null)
  const [events, setEvents] = useState<LearnEventOut[]>([])
  const [loaded, setLoaded] = useState(false) // la prima risposta è arrivata (anche «nessun apprendimento»)
  const [readFailed, setReadFailed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [pausing, setPausing] = useState(false)
  const lastN = useRef(0)
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const alive = useRef(true)
  const seen = useRef("") // stato e domanda dell'ultima lettura: la lista delle fonti si aggiorna solo se cambiano

  const apply = useCallback(
    (next: LearnOut) => {
      lastN.current = Math.max(lastN.current, next.last_n)
      setState(next)
      setEvents((prev) => mergeEvents(prev, next.events))
      setPausing((p) => p && next.status !== "in_pausa" && !next.question)
      setReadFailed(false)
      setLoaded(true)
      const key = `${next.status}|${next.question ?? ""}`
      if (key !== seen.current) {
        seen.current = key
        queryClient.invalidateQueries({ queryKey: [K.learning] })
      }
    },
    [queryClient],
  )

  const read = useCallback(async (): Promise<LearnOut | null | "fail"> => {
    for (let i = 0; i <= RETRIES.length; i++) {
      try {
        const r = await SourcesService.learningState({
          path: { source_id: sourceId },
          query: { after: lastN.current },
        })
        return r.data
      } catch (e) {
        if (statusOf(e) === 404) return null // nessun apprendimento: si parte da zero
        if (i < RETRIES.length)
          await new Promise((ok) => setTimeout(ok, RETRIES[i]))
      }
    }
    return "fail"
  }, [sourceId])

  const tick = useCallback(async () => {
    clearTimeout(timer.current)
    if (!alive.current) return
    if (document.hidden) {
      timer.current = setTimeout(tick, SLOW) // scheda nascosta: niente richieste
      return
    }
    const got = await read()
    if (!alive.current) return
    let next: number | null = SLOW
    if (got === "fail") setReadFailed(true)
    else if (got === null) {
      setState(null)
      setLoaded(true)
      next = null // niente da seguire finché l'utente non avvia
    } else {
      apply(got)
      next = nextDelay(got.status, true)
    }
    if (next !== null) timer.current = setTimeout(tick, next)
  }, [apply, read])

  useEffect(() => {
    alive.current = true
    if (!enabled) return
    lastN.current = 0
    seen.current = ""
    setEvents([])
    setState(null)
    setLoaded(false)
    setError("")
    tick()
    const wake = () => !document.hidden && tick()
    document.addEventListener("visibilitychange", wake)
    return () => {
      alive.current = false
      clearTimeout(timer.current)
      document.removeEventListener("visibilitychange", wake)
    }
  }, [enabled, tick])

  /** Un comando: in corso, errore in chiaro, e il controllo riparte se serve. */
  const run = useCallback(
    async (fn: () => Promise<{ data: LearnOut }>): Promise<boolean> => {
      setBusy(true)
      setError("")
      try {
        apply((await fn()).data)
        clearTimeout(timer.current)
        timer.current = setTimeout(tick, 600)
        return true
      } catch (e) {
        setError(errorText(e))
        if (statusOf(e) === 409) tick() // già cambiato: si rilegge lo stato
        return false
      } finally {
        setBusy(false)
      }
    },
    [apply, tick],
  )

  const path = { source_id: sourceId }
  return {
    state,
    events,
    loaded,
    readFailed,
    busy,
    error,
    pausing,
    retryRead: tick,
    clearError: () => setError(""),
    start: (body: { login_url?: string | null; confirmed?: boolean }) =>
      run(() => SourcesService.startLearning({ path, body })),
    answer: (answer: "fatto" | "si" | "no" | "annulla" | "riprova") =>
      run(() => SourcesService.answerLearning({ path, body: { answer } })),
    confirm: (accept: boolean) =>
      run(() => SourcesService.confirmLearning({ path, body: { accept } })),
    pause: async () => {
      setPausing(true)
      if (!(await run(() => SourcesService.pauseLearning({ path }))))
        setPausing(false)
    },
    step: () => run(() => SourcesService.stepLearning({ path })),
    /** `confirmed`: l'utente ha appena visto il costo della nuova lettura (senza, il lavoro lo richiede). */
    review: (confirmed = false) =>
      run(() => SourcesService.reviewLearning({ path, body: { confirmed } })),
    redoLogin: () => run(() => SourcesService.redoLogin({ path })),
    correct: (body: LearnCorrectIn) =>
      run(() => SourcesService.correctLearning({ path, body })),
  }
}
