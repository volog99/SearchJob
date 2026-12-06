// Lettura animata (F36): la pagina del documento con le parole che si accendono una dopo l'altra, poi i dati che ne
// sono venuti. Tutto sul PC: parole e immagine arrivano dal backend locale, mai da un'AI.
// `useReadingPlayback` tiene il tempo e i dati; `ReadingPageView` disegna la pagina; `DocumentReading` li unisce per
// l'anteprima del documento, e la finestra «Dati trovati» li usa a pezzi (pagina a sinistra, dati a destra).
import { useQuery } from "@tanstack/react-query"
import { ChevronLeft, ChevronRight, RotateCcw } from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { DocumentsService } from "@/client"
import { Button } from "@/components/ui/button"
import { K } from "@/lib/queryKeys"
import { boxStyle, readingNote, visibleWords } from "./readingPlan"

const WORDS_MS = 2000 // le parole si accendono in due secondi
const FIELD_MS = 350 // poi un dato letto ogni 350 ms

function useReducedMotion() {
  const [reduced, setReduced] = useState(
    () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches,
  )
  useEffect(() => {
    const m = window.matchMedia?.("(prefers-reduced-motion: reduce)")
    if (!m) return
    const on = () => setReduced(m.matches)
    m.addEventListener("change", on)
    return () => m.removeEventListener("change", on)
  }, [])
  return Boolean(reduced)
}

function usePageImage(id: string, page: number, enabled: boolean) {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => {
    if (!enabled) return
    let created: string | null = null
    let stale = false
    setUrl(null)
    DocumentsService.pageImage({
      path: { document_id: id },
      query: { page },
      responseType: "blob",
    })
      .then((r) => {
        if (stale) return
        created = URL.createObjectURL(r.data as unknown as Blob)
        setUrl(created)
      })
      .catch(() => {})
    return () => {
      stale = true
      if (created) URL.revokeObjectURL(created) // la pagina decifrata non resta in memoria
    }
  }, [id, page, enabled])
  return url
}

export function readingProblem(status: number | undefined): string {
  if (status === 409) return "Sblocca la cassaforte per vedere la lettura."
  if (status === 415)
    return "Di questo tipo di file non si mostrano le pagine: guarda il testo nell'anteprima."
  if (status === 422)
    return "Questo file non si può mostrare: è rovinato o protetto da password."
  return "La lettura di questa pagina non è disponibile."
}

/**
 * Tempo e dati della lettura di un documento. `analysisKey` cambia quando finisce l'analisi (i dati nuovi arrivano
 * e si animano senza rifare il passaggio sulle parole).
 */
export function useReadingPlayback(
  id: string,
  analysisKey = "",
  enabled = true,
) {
  const [page, setPage] = useState(0)
  const [run, setRun] = useState(0)
  const [elapsed, setElapsed] = useState(0)
  const elapsedRef = useRef(0)
  const lastRun = useRef(0)
  const reduced = useReducedMotion()
  const image = usePageImage(id, page, enabled)
  const query = useQuery({
    queryKey: [K.documentReading, id, page, analysisKey],
    queryFn: () =>
      DocumentsService.reading({
        path: { document_id: id },
        query: { page },
      }).then((r) => r.data),
    retry: false,
    enabled,
    placeholderData: (previous) => previous, // le parole restano mentre arrivano i dati dell'analisi
  })
  const data = query.data
  const words = data?.words ?? []
  const fields = data?.fields ?? []
  const unplaced = data?.unplaced ?? []
  const total = WORDS_MS + fields.length * FIELD_MS
  // il tempo parte quando i dati sono arrivati e a ogni «Rivedi la lettura»; se arrivano solo dati nuovi e le parole
  // erano già tutte accese si riparte dai dati
  // biome-ignore lint/correctness/useExhaustiveDependencies: `run` e `data` fanno ripartire l'animazione
  useEffect(() => {
    if (!data) return
    if (reduced) return setElapsed(total)
    const again = run !== lastRun.current
    lastRun.current = run
    const base = !again && elapsedRef.current >= WORDS_MS ? WORDS_MS : 0
    const start = performance.now() - base
    let frame = 0
    const tick = (now: number) => {
      elapsedRef.current = now - start
      setElapsed(now - start)
      if (now - start < total) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [data, run, reduced])
  const shown = visibleWords(elapsed, words.length, WORDS_MS, reduced)
  const fieldsShown = reduced
    ? fields.length
    : Math.max(0, Math.floor((elapsed - WORDS_MS) / FIELD_MS))
  return {
    page,
    setPage,
    rerun: () => {
      elapsedRef.current = 0
      setRun(run + 1)
    },
    reduced,
    image,
    query,
    data,
    words,
    fields,
    unplaced,
    shown,
    fieldsShown,
    visibleFields: fields.slice(0, fieldsShown),
    pages: data?.pages ?? 1,
  }
}

export type ReadingPlayback = ReturnType<typeof useReadingPlayback>

/** La pagina con le parole (sottolineate) e i dati letti (riquadri pieni): due segni diversi, non solo due colori. */
export function ReadingPageView({
  pb,
  name,
  withList = false,
}: {
  pb: ReadingPlayback
  name: string
  /** Elenco «dati letti» sotto la pagina (anteprima del documento); nella finestra stanno nelle colonne. */
  withList?: boolean
}) {
  const { data, words, image, page, pages, visibleFields } = pb
  if (pb.query.isError)
    return (
      <p className="p-4 text-sm text-muted-foreground" role="status">
        {readingProblem(
          (pb.query.error as { response?: { status?: number } })?.response
            ?.status,
        )}
      </p>
    )
  return (
    <div className="flex flex-col gap-3" data-testid="lettura-animata">
      <div className="relative mx-auto w-fit max-w-full">
        {image ? (
          <img
            src={image}
            alt={`Pagina ${page + 1} di ${name}`}
            className="max-h-[min(58vh,560px)] w-auto max-w-full rounded-md border bg-muted"
          />
        ) : (
          <div className="h-64 w-48 animate-pulse rounded-md bg-muted" />
        )}
        <div
          className="pointer-events-none absolute inset-0"
          aria-hidden="true"
        >
          {words.slice(0, pb.shown).map((w, i) => (
            <span
              key={i}
              data-testid="parola"
              className="absolute border-b-2 border-info/70 bg-info/10"
              style={boxStyle(w)}
            />
          ))}
          {visibleFields.flatMap((f) =>
            f.words.map((i) => (
              <span
                key={`${f.label}-${i}`}
                data-testid="parola-trovata"
                className="absolute rounded-[2px] border-2 border-success bg-success/30"
                style={boxStyle(words[i])}
              />
            )),
          )}
        </div>
      </div>
      <p className="text-sm text-muted-foreground" role="status">
        {data ? readingNote(data.method, words.length) : "Leggo la pagina…"}
      </p>
      {withList && visibleFields.length > 0 && (
        <ul
          className="flex flex-wrap gap-2 text-sm"
          data-testid="dati-letti"
          aria-live="polite"
        >
          {visibleFields.map((f) => (
            <li
              key={`${f.label}-${f.value}`}
              className="rounded-full bg-success-soft px-2 py-0.5"
            >
              {f.label}: {f.value}
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap items-center gap-2">
        {pages > 1 && (
          <>
            <Button
              variant="outline"
              size="sm"
              aria-label="Pagina precedente"
              disabled={page === 0}
              onClick={() => pb.setPage(page - 1)}
            >
              <ChevronLeft className="size-4" />
            </Button>
            <span className="text-sm">
              Pagina {page + 1} di {pages}
            </span>
            <Button
              variant="outline"
              size="sm"
              aria-label="Pagina successiva"
              disabled={page >= pages - 1}
              onClick={() => pb.setPage(page + 1)}
            >
              <ChevronRight className="size-4" />
            </Button>
          </>
        )}
        <Button
          variant="outline"
          size="sm"
          disabled={!data || words.length === 0}
          onClick={pb.rerun}
        >
          <RotateCcw className="size-4" /> Rivedi la lettura
        </Button>
      </div>
    </div>
  )
}

export default function DocumentReading({
  id,
  name,
}: {
  id: string
  name: string
}) {
  const pb = useReadingPlayback(id)
  return (
    <div className="p-3">
      <ReadingPageView pb={pb} name={name} withList />
    </div>
  )
}
