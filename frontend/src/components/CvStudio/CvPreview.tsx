// Anteprima del CV mentre si scrive: HTML del modello in un iframe isolato (sandbox, nessuno script).
// Il foglio è un A4 a grandezza reale ridotto in scala per entrare nella colonna: niente scorrimento
// laterale, nemmeno a 390 px (piano M6).
import { useEffect, useRef, useState } from "react"

import { CvService } from "@/client"

import { A4_HEIGHT, A4_WIDTH, sheetScale } from "./sheet"

const WAIT_MS = 500

export default function CvPreview({
  profileId,
  style,
  sheet,
  settings,
}: {
  profileId: string
  style: "ats" | "moderno" | "europass"
  sheet: Record<string, unknown>
  settings: Record<string, unknown>
}) {
  const [html, setHtml] = useState("")
  const [error, setError] = useState(false)
  const [width, setWidth] = useState(0)
  const box = useRef<HTMLDivElement>(null)
  const draft = JSON.stringify({ style, sheet, settings })
  useEffect(() => {
    let stale = false // una risposta lenta di una bozza vecchia non deve coprire quella nuova
    const timer = setTimeout(() => {
      CvService.preview({
        path: { profile_id: profileId },
        body: JSON.parse(draft),
        responseType: "text",
      })
        .then((r) => {
          if (stale) return
          setHtml(String(r.data ?? ""))
          setError(false)
        })
        .catch(() => !stale && setError(true))
    }, WAIT_MS)
    return () => {
      stale = true
      clearTimeout(timer)
    }
  }, [profileId, draft])
  useEffect(() => {
    const el = box.current
    if (!el || typeof ResizeObserver === "undefined") return
    const measure = () => setWidth(el.clientWidth)
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  const scale = sheetScale(width)
  // CV quasi vuoto (profilo nuovo): si dice cosa manca invece di mostrare un foglio bianco (G21)
  const list = (k: string) =>
    Array.isArray(sheet[k]) ? (sheet[k] as unknown[]).length : 0
  const almostEmpty = !list("work") && !list("skills") && !list("education")
  return (
    <section className="flex min-w-0 flex-col gap-2">
      <span className="text-[13px] text-muted-foreground">
        Anteprima (si aggiorna mentre scrivi)
      </span>
      {almostEmpty && (
        <span className="text-[13px] text-muted-foreground">
          Il CV è quasi vuoto: aggiungi esperienze, competenze e studi nel
          Profilo (o carica un documento) e l'anteprima si riempie.
        </span>
      )}
      {error && (
        <span className="text-[13px] text-warning">
          Anteprima non disponibile: controlla i dati inseriti.
        </span>
      )}
      <div
        ref={box}
        className="w-full overflow-hidden rounded-[10px] border border-border-strong bg-white" // colori-ok: foglio bianco voluto
        style={{ height: Math.round(A4_HEIGHT * scale) }}
      >
        <iframe
          title="Anteprima del CV"
          sandbox=""
          srcDoc={html}
          className="block origin-top-left border-0 bg-white" // colori-ok: foglio bianco voluto
          style={{
            width: A4_WIDTH,
            height: A4_HEIGHT,
            transform: `scale(${scale})`,
          }}
          data-testid="anteprima-cv"
        />
      </div>
    </section>
  )
}
