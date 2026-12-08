// Barra di stato in basso (spec ridisegno R2, C28 e C127): 24 px, superficie 1, testo muto 12 px. A sinistra
// l'attività (clic: elenco), «Salvato alle …» (clic: «Le mie azioni» con Annulla) e la connessione; a destra le
// scorciatoie. Sul telefono è nascosta.
import { useRouterState } from "@tanstack/react-router"
import { type ReactNode, useEffect, useState } from "react"

import AiSpend from "@/components/Common/AiSpend"
import MyActionsButton from "@/components/MyActions/MyActionsButton"
import ActivityButton, {
  type RunningTask,
} from "@/components/Tasks/ActivityButton"
import { useActiveTasks } from "@/components/Tasks/useActiveTasks"
import { useHandoffWarning } from "@/components/Tasks/useHandoffWarning"
import { useOnline } from "@/hooks/useOnline"
import { formatTime, useSaveStatus } from "@/hooks/useSaveStatus"
import { OPEN_PALETTE, OPEN_SHORTCUTS } from "@/lib/shortcuts"
import { cn } from "@/lib/utils"

export type { RunningTask }

const SLOW_PAGE_MS = 3000

const emit = (name: string) => () => window.dispatchEvent(new CustomEvent(name))

export function StatusBarView({
  running,
  savedAt,
  online,
  pageLoading,
  activity,
  actions,
  spend,
}: {
  /** «Spesa AI di dicembre …»: il collegamento al budget (R9, F54). */
  spend?: ReactNode
  running: RunningTask[]
  savedAt: Date | null
  online: boolean
  pageLoading: boolean
  /** Al posto del testo semplice: il pulsante che apre l'elenco delle attività. */
  activity?: ReactNode
  /** Al posto di «Salvato alle …»: il pulsante che apre «Le mie azioni». */
  actions?: ReactNode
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
      className="bg-background text-muted-foreground sticky bottom-0 z-10 hidden md:flex h-6 shrink-0 items-center gap-4 border-t px-3 text-xs"
    >
      <span role="status" className="sr-only">
        {announce}
      </span>
      {activity ?? (
        <span aria-hidden="true" className="min-w-0 truncate">
          {typeof first?.progress === "number" && !pageLoading ? (
            <>
              {announce}
              {" · "}
              <span className="font-mono tabular-nums">
                {Math.round(first.progress)} %
              </span>
            </>
          ) : (
            announce
          )}
        </span>
      )}
      {actions ??
        (savedAt && (
          <span className="shrink-0">
            Salvato alle{" "}
            <span className="font-mono tabular-nums">
              {formatTime(savedAt)}
            </span>
          </span>
        ))}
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
      <span className="flex-1" />
      {spend}
      <button
        type="button"
        className="hover:text-foreground flex shrink-0 items-center gap-1 rounded outline-none focus-visible:ring-2 focus-visible:ring-ring"
        onClick={emit(OPEN_SHORTCUTS)}
      >
        <kbd className="bg-surface-2 rounded border px-1 font-mono text-[11px]">
          ?
        </kbd>
        scorciatoie
      </button>
      <button
        type="button"
        className="hover:text-foreground flex shrink-0 items-center gap-1 rounded outline-none focus-visible:ring-2 focus-visible:ring-ring max-lg:hidden"
        onClick={emit(OPEN_PALETTE)}
      >
        <kbd className="bg-surface-2 rounded border px-1 font-mono text-[11px]">
          Ctrl K
        </kbd>
        cerca o esegui
      </button>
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
  useHandoffWarning(running) // il CAPTCHA dell'indagine si annuncia in ogni pagina
  return (
    <StatusBarView
      running={running}
      savedAt={savedAt}
      online={online}
      pageLoading={pageLoading}
      activity={<ActivityButton pageLoading={pageLoading} />}
      actions={<MyActionsButton savedAt={savedAt} />}
      spend={<AiSpend />}
    />
  )
}
