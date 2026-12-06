// Screenshot salvati: miniature e vista grande nella finestra (frecce, Esc). Il file si legge con il token
// dell'amministratore, quindi con il client generato e non con un `<img src>` diretto.
import { ChevronLeft, ChevronRight, X } from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { CollaudoService } from "@/client"

export type Shot = { giro: number; voce: string; nome: string }

/** Indirizzo locale dell'immagine, o `null` finché si carica e se non si legge. */
export function useShotUrl(shot: Shot): string | null {
  const [url, setUrl] = useState<string | null>(null)
  const { giro, voce, nome } = shot
  useEffect(() => {
    let created: string | null = null
    let alive = true
    setUrl(null)
    CollaudoService.collaudoScreenshotFile({
      path: { giro, voce, nome },
      responseType: "blob",
    })
      .then((r) => {
        created = URL.createObjectURL(r.data as unknown as Blob)
        if (alive) setUrl(created)
        else URL.revokeObjectURL(created)
      })
      .catch(() => {})
    return () => {
      alive = false
      if (created) URL.revokeObjectURL(created)
    }
  }, [giro, voce, nome])
  return url
}

export function Thumb({
  shot,
  label,
  onOpen,
}: {
  shot: Shot
  label: string
  onOpen: () => void
}) {
  const url = useShotUrl(shot)
  return (
    <button
      type="button"
      className="thumb"
      aria-label={label}
      onClick={onOpen}
      data-testid="collaudo-miniatura"
    >
      {url && <img src={url} alt="" />}
    </button>
  )
}

function Big({ shot }: { shot: Shot }) {
  const url = useShotUrl(shot)
  return url ? (
    <img src={url} alt={`Screenshot ${shot.nome}`} />
  ) : (
    <p className="hint">Carico l'immagine…</p>
  )
}

export default function ShotViewer({
  shots,
  start,
  onClose,
}: {
  shots: Shot[]
  start: number
  onClose: () => void
}) {
  const [at, setAt] = useState(start)
  const close = useRef<HTMLButtonElement>(null)
  const go = (d: number) => setAt((i) => (i + d + shots.length) % shots.length)
  useEffect(() => {
    close.current?.focus()
  }, [])
  // il tasto Esc chiude solo la vista grande, non la scheda
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") {
      e.stopPropagation()
      onClose()
    } else if (e.key === "ArrowRight") go(1)
    else if (e.key === "ArrowLeft") go(-1)
  }
  return (
    <div
      className="viewer"
      role="dialog"
      aria-modal="true"
      aria-label="Screenshot"
      onKeyDown={onKey}
    >
      <div className="vb">
        <button
          type="button"
          className="icob"
          aria-label="Precedente"
          disabled={shots.length < 2}
          onClick={() => go(-1)}
        >
          <ChevronLeft aria-hidden className="ic" />
        </button>
        <span className="stat">
          {at + 1} di {shots.length}
        </span>
        <button
          type="button"
          className="icob"
          aria-label="Successivo"
          disabled={shots.length < 2}
          onClick={() => go(1)}
        >
          <ChevronRight aria-hidden className="ic" />
        </button>
        <button
          ref={close}
          type="button"
          className="btn g"
          style={{ marginLeft: "auto" }}
          onClick={onClose}
        >
          <X aria-hidden className="ic" />
          Chiudi
        </button>
      </div>
      <div className="vi">
        <Big shot={shots[at]} />
      </div>
    </div>
  )
}
