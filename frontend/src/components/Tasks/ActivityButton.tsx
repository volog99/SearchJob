// Attività nella barra di stato (spec ridisegno R2, C28): a sinistra «Pronto» o il lavoro in corso; il clic apre
// l'elenco delle attività con fasi e barra. Non c'è più un'icona «Attività» nell'intestazione.
import { useEffect, useState } from "react"

import TaskProgress from "@/components/Tasks/TaskProgress"
import { useActiveTasks } from "@/components/Tasks/useActiveTasks"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import { OPEN_ACTIVITY } from "@/lib/shortcuts"
import { cn } from "@/lib/utils"

export type RunningTask = { label: string; progress?: number | null }

/** Il testo della barra: un solo lavoro con la sua percentuale, più lavori contati, altrimenti «Pronto». */
export function activityText(
  running: RunningTask[],
  queued: number,
  pageLoading: boolean,
): string {
  if (pageLoading) return "Caricamento della pagina…"
  if (running.length > 1) return `${running.length} attività in corso`
  const first = running[0]
  if (first)
    return typeof first.progress === "number"
      ? `${first.label} · ${Math.round(first.progress)} %`
      : first.label
  if (queued)
    return queued === 1 ? "1 attività in coda" : `${queued} attività in coda`
  return "Pronto"
}

export default function ActivityButton({
  pageLoading = false,
}: {
  pageLoading?: boolean
}) {
  const { list, running, finished, clearFinished } = useActiveTasks()
  const [open, setOpen] = useState(false)
  useEffect(() => {
    const show = () => setOpen(true) // dalla palette: «Attività in corso e finite»
    window.addEventListener(OPEN_ACTIVITY, show)
    return () => window.removeEventListener(OPEN_ACTIVITY, show)
  }, [])
  const queued = list.filter((t) => t.status === "queued").length
  const busy = running.length > 0 || queued > 0
  return (
    <Popover
      open={open}
      onOpenChange={(o) => {
        setOpen(o)
        if (o) clearFinished()
      }}
    >
      <PopoverTrigger asChild>
        <button
          type="button"
          aria-haspopup="dialog"
          aria-label={
            running.length
              ? `Attività in corso (${running.length})`
              : finished
                ? `Attività (${finished} finite)`
                : "Attività"
          }
          title="Attività in corso e finite"
          className="hover:bg-surface-3 hover:text-foreground -ml-1.5 flex min-w-0 items-center gap-2 rounded px-1.5 outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {busy && (
            <span
              aria-hidden="true"
              className="bg-primary size-1.5 shrink-0 animate-pulse-dot rounded-full"
            />
          )}
          <span aria-hidden="true" className="truncate">
            {activityText(running, queued, pageLoading)}
          </span>
          {!busy && finished > 0 && (
            <span aria-hidden="true" className="text-success shrink-0">
              · {finished} {finished === 1 ? "finita" : "finite"}
            </span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent
        side="top"
        align="start"
        className={cn("flex w-96 max-w-[calc(100vw-1rem)] flex-col gap-4")}
      >
        <div className="flex items-baseline justify-between">
          <h2 className="text-[15px] font-semibold">Attività</h2>
          <span className="text-muted-foreground text-xs">
            {running.length
              ? `${running.length} in corso`
              : finished
                ? `${finished} ${finished === 1 ? "finita" : "finite"}`
                : "nessuna in corso"}
          </span>
        </div>
        {list.length === 0 && (
          <p className="text-muted-foreground text-sm">
            Nessuna attività in corso. Le ricerche, le analisi e gli invii
            compaiono qui mentre lavorano.
          </p>
        )}
        {list.map((t) => (
          <div key={t.id} className="flex flex-col gap-1.5">
            <span className="text-sm font-medium">
              {t.label}
              {t.status === "queued" && (
                <span className="text-muted-foreground"> · in coda</span>
              )}
              {t.status === "error" && (
                <span className="text-destructive"> · non riuscita</span>
              )}
            </span>
            {t.status === "error" ? (
              <span className="text-destructive text-sm">
                {(t.error ?? "").split("\n")[0]}
              </span>
            ) : (
              <TaskProgress task={t} label={t.label} />
            )}
          </div>
        ))}
      </PopoverContent>
    </Popover>
  )
}
