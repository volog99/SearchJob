// Icona «Attività» nell'intestazione: i lavori in corso con la loro barra, visibili da ogni pagina.
import { useQuery } from "@tanstack/react-query"
import { Loader2 } from "lucide-react"
import { useEffect } from "react"

import { TasksService } from "@/client"
import TaskProgress from "@/components/Tasks/TaskProgress"
import { Button } from "@/components/ui/button"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import { TASK_STARTED } from "@/lib/waitTask"

const isRunning = (s: string) => s === "queued" || s === "running"

export default function ActivityButton() {
  const active = useQuery({
    queryKey: ["tasks-active"],
    queryFn: () => TasksService.activeTasks().then((r) => r.data),
    // veloce solo mentre qualcosa lavora; altrimenti un controllo ogni tanto
    refetchInterval: (q) =>
      (q.state.data ?? []).some((t) => isRunning(t.status)) ? 1500 : 30000,
  })
  const { refetch } = active
  useEffect(() => {
    const onStart = () => refetch()
    window.addEventListener(TASK_STARTED, onStart)
    return () => window.removeEventListener(TASK_STARTED, onStart)
  }, [refetch])
  const list = active.data ?? []
  const running = list.filter((t) => isRunning(t.status))
  if (!list.length) return null
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          aria-label={`Attività in corso (${running.length})`}
          className="relative"
        >
          <Loader2
            className={`size-5 ${running.length ? "animate-spin" : ""}`}
          />
          {running.length > 0 && (
            <span className="absolute -right-0.5 -top-0.5 rounded-full bg-primary px-1 text-[10px] text-primary-foreground">
              {running.length}
            </span>
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="flex w-96 flex-col gap-4">
        <span className="text-sm font-semibold">Attività</span>
        {list.map((t) => (
          <div key={t.id} className="flex flex-col gap-1">
            <span className="text-xs text-muted-foreground">
              {t.label}
              {t.status === "queued" && " · in coda"}
              {t.status === "error" && " · non riuscita"}
            </span>
            {t.status === "error" ? (
              <span className="text-sm text-destructive">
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
