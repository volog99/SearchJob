// Anteprima del CV mentre si scrive: HTML del modello in un iframe isolato (sandbox, nessuno script).
import { useEffect, useState } from "react"

import { CvService } from "@/client"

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
  return (
    <section className="flex flex-col gap-2">
      <span className="text-sm text-muted-foreground">
        Anteprima (si aggiorna mentre scrivi)
      </span>
      {error && (
        <span className="text-sm text-warning">
          Anteprima non disponibile: controlla i dati inseriti.
        </span>
      )}
      <iframe
        title="Anteprima del CV"
        sandbox=""
        srcDoc={html}
        className="h-[1000px] w-full rounded-md border bg-white shadow-sm"
        data-testid="anteprima-cv"
      />
    </section>
  )
}
