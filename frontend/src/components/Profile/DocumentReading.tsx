// Lettura animata (F36): la pagina del documento con le parole che si accendono una dopo l'altra, poi i dati che ne
// sono venuti. Tutto sul PC: parole e immagine arrivano dal backend locale, mai da un'AI.
import { useQuery } from "@tanstack/react-query"
import { ChevronLeft, ChevronRight, RotateCcw } from "lucide-react"
import { useEffect, useState } from "react"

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

function usePageImage(id: string, page: number) {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => {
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
  }, [id, page])
  return url
}

function problem(status: number | undefined): string {
  if (status === 409) return "Sblocca la cassaforte per vedere la lettura."
  if (status === 415)
    return "Di questo tipo di file non si mostrano le pagine: guarda il testo nell'anteprima."
  return "La lettura di questa pagina non è disponibile."
}

export default function DocumentReading({
  id,
  name,
}: {
  id: string
  name: string
}) {
  const [page, setPage] = useState(0)
  const [run, setRun] = useState(0)
  const [elapsed, setElapsed] = useState(0)
  const reduced = useReducedMotion()
  const image = usePageImage(id, page)
  const reading = useQuery({
    queryKey: [K.documentReading, id, page],
    queryFn: () =>
      DocumentsService.reading({
        path: { document_id: id },
        query: { page },
      }).then((r) => r.data),
    retry: false,
  })
  const data = reading.data
  const words = data?.words ?? []
  const fields = data?.fields ?? []
  // il tempo parte quando i dati sono arrivati e a ogni «Rivedi la lettura»
  // biome-ignore lint/correctness/useExhaustiveDependencies: `run` e `data` fanno ripartire l'animazione
  useEffect(() => {
    if (!data) return
    const total = WORDS_MS + fields.length * FIELD_MS
    if (reduced) return setElapsed(total)
    const start = performance.now()
    setElapsed(0)
    let frame = 0
    const tick = (now: number) => {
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
  const visibleFields = fields.slice(0, fieldsShown)
  if (reading.isError)
    return (
      <p className="p-4 text-sm text-destructive" role="alert">
        {problem(
          (reading.error as { response?: { status?: number } })?.response
            ?.status,
        )}
      </p>
    )
  const pages = data?.pages ?? 1
  return (
    <div className="flex flex-col gap-3 p-3" data-testid="lettura-animata">
      <div className="relative mx-auto w-fit max-w-full">
        {image ? (
          <img
            src={image}
            alt={`Pagina ${page + 1} di ${name}`}
            className="max-h-[40vh] max-w-full rounded-md border bg-muted"
          />
        ) : (
          <div className="h-64 w-48 animate-pulse rounded-md bg-muted" />
        )}
        <div
          className="pointer-events-none absolute inset-0"
          aria-hidden="true"
        >
          {words.slice(0, shown).map((w, i) => (
            <span
              key={i}
              data-testid="parola"
              className="absolute rounded-[2px] bg-info/35 outline outline-1 outline-info"
              style={boxStyle(w)}
            />
          ))}
          {visibleFields.flatMap((f) =>
            f.words.map((i) => (
              <span
                key={`${f.label}-${i}`}
                data-testid="parola-trovata"
                className="absolute rounded-[2px] border-2 border-success bg-success/45"
                style={boxStyle(words[i])}
              />
            )),
          )}
        </div>
      </div>
      <p className="text-sm text-muted-foreground" role="status">
        {data ? readingNote(data.method, words.length) : "Leggo la pagina…"}
      </p>
      {visibleFields.length > 0 && (
        <ul className="flex flex-wrap gap-2 text-sm" data-testid="dati-letti">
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
              onClick={() => setPage(page - 1)}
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
              onClick={() => setPage(page + 1)}
            >
              <ChevronRight className="size-4" />
            </Button>
          </>
        )}
        <Button
          variant="outline"
          size="sm"
          disabled={!data || words.length === 0}
          onClick={() => setRun(run + 1)}
        >
          <RotateCcw className="size-4" /> Rivedi la lettura
        </Button>
      </div>
    </div>
  )
}
