// Indicatore del salvataggio automatico (spec 2026-11-10 §4): puntino pulsante + «Salvataggio…», spunta +
// «Salvato alle 14:32» (ora in mono; dopo 5 s solo il testo in muto), «Non salvato · Riprova» finché non riesce.
import { Check } from "lucide-react"
import { type ReactNode, useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { formatTime, type SaveStatus } from "@/hooks/useSaveStatus"
import { cn } from "@/lib/utils"

const FRESH_MS = 5000

export default function SaveIndicator({
  status,
  savedAt,
  onRetry,
  onUndo,
  reason,
  className,
  children,
}: {
  status: SaveStatus
  savedAt?: Date | null
  onRetry?: () => void
  /** Se c'è, dopo il salvataggio compare «· Annulla»: l'ultima modifica si può rimettere com'era. */
  onUndo?: () => void
  /** Motivo dell'errore, se c'è: «Non salvato: nuovo tentativo · Riprova». */
  reason?: string
  className?: string
  /** Testo per lo stato «idle» (es. «Si salva da solo»); di norma niente. */
  children?: ReactNode
}) {
  // la spunta resta 5 s dall'ultimo salvataggio, poi rimane solo l'ora in muto
  const [fresh, setFresh] = useState(false)
  // biome-ignore lint/correctness/useExhaustiveDependencies: un nuovo salvataggio alla stessa ora riaccende la spunta
  useEffect(() => {
    if (status !== "saved") return
    setFresh(true)
    const t = setTimeout(() => setFresh(false), FRESH_MS)
    return () => clearTimeout(t)
  }, [status, savedAt])

  return (
    <output
      aria-live="polite"
      data-testid="stato-salvataggio"
      data-state={status}
      className={cn(
        "inline-flex min-h-8 items-center gap-1.5 text-[13px] text-muted-foreground",
        className,
      )}
    >
      {status === "saving" && (
        <>
          <span
            aria-hidden="true"
            className="bg-primary size-1.5 shrink-0 rounded-full animate-pulse-dot"
          />
          Salvataggio…
        </>
      )}
      {status === "saved" && (
        <>
          {fresh && (
            <Check
              aria-hidden="true"
              className="text-success size-3.5 shrink-0 animate-check-pop"
            />
          )}
          <span>
            Salvato alle{" "}
            <span className="font-mono tabular-nums">
              {formatTime(savedAt ?? new Date())}
            </span>
          </span>
          {onUndo && (
            <>
              {" · "}
              <Button
                size="sm"
                variant="ghost"
                className="text-foreground-secondary h-auto px-1.5 py-0.5 text-[13px]"
                onClick={onUndo}
              >
                Annulla
              </Button>
            </>
          )}
        </>
      )}
      {status === "error" && (
        <>
          <span className="text-destructive">
            Non salvato{reason ? `: ${reason}` : ""}
          </span>
          {" · "}
          <Button
            size="sm"
            variant="link"
            className="text-destructive h-auto p-0 text-[13px]"
            onClick={onRetry}
          >
            Riprova
          </Button>
        </>
      )}
      {status === "idle" && children}
    </output>
  )
}
