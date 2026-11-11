// Barra di stato in basso (spec 2026-11-10 §4): 24 px, superficie 1, testo muto 12 px. A sinistra «Pronto» o
// l'attività in corso, a destra l'ultimo salvataggio e il puntino della connessione. Sul telefono è nascosta.
import { useRouterState } from "@tanstack/react-router"
import { useEffect, useState } from "react"

import { useActiveTasks } from "@/components/Tasks/useActiveTasks"
import { useOnline } from "@/hooks/useOnline"
import { formatTime, useSaveStatus } from "@/hooks/useSaveStatus"
import { cn } from "@/lib/utils"

export type RunningTask = { label: string; progress?: number | null }

const SLOW_PAGE_MS = 3000

export function StatusBarView({
  running,
  savedAt,
  online,
  pageLoading,
}: {
  running: RunningTask[]
  savedAt: Date | null
  online: boolean
  pageLoading: boolean
}) {
  const first = running[0]
  // al lettore di schermo solo il cambio di stato, non ogni percentuale (A3)
  const announce = pageLoading
    ? "Caricamento della pagina…"
    : running.length > 1
      ? `${running.length} attività in corso`
      : (first?.label ?? "Pronto")
  return (
    <div
      data-slot="status-bar"
      data-testid="barra-di-stato"
      className="bg-card text-muted-foreground sticky bottom-0 z-10 hidden md:flex h-6 shrink-0 items-center gap-4 border-t px-4 text-xs"
    >
      <span role="status" className="sr-only">
        {announce}
      </span>
      <span aria-hidden="true" className="min-w-0 flex-1 truncate">
        {pageLoading ? (
          "Caricamento della pagina…"
        ) : running.length > 1 ? (
          `${running.length} attività in corso`
        ) : first ? (
          <>
            {first.label}
            {typeof first.progress === "number" && (
              <>
                {" · "}
                <span className="font-mono tabular-nums">
                  {Math.round(first.progress)} %
                </span>
              </>
            )}
          </>
        ) : (
          "Pronto"
        )}
      </span>
      {savedAt && (
        <span className="shrink-0">
          Salvato alle{" "}
          <span className="font-mono tabular-nums">{formatTime(savedAt)}</span>
        </span>
      )}
      <span className="flex shrink-0 items-center gap-1.5">
        <span
          aria-hidden="true"
          className={cn(
            "size-1.5 rounded-full",
            online ? "bg-success" : "bg-warning animate-pulse-dot",
          )}
        />
        {online ? "Collegato" : "Senza connessione"}
      </span>
    </div>
  )
}

/** Un cambio di pagina che dura più di 3 s lo si dice nella barra. */
function useSlowPage() {
  const pending = useRouterState({ select: (s) => s.status === "pending" })
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    if (!pending) {
      setSlow(false)
      return
    }
    const t = setTimeout(() => setSlow(true), SLOW_PAGE_MS)
    return () => clearTimeout(t)
  }, [pending])
  return slow
}

export default function StatusBar() {
  const { running } = useActiveTasks({ refreshOnFinish: true })
  const { savedAt } = useSaveStatus()
  const { online } = useOnline()
  const pageLoading = useSlowPage()
  return (
    <StatusBarView
      running={running}
      savedAt={savedAt}
      online={online}
      pageLoading={pageLoading}
    />
  )
}
