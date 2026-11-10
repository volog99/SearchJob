// Icona «Attività» nell'intestazione (spec 2026-11-10 §4): anello di avanzamento con il conteggio dei lavori in
// corso, badge «n finite» finché non si apre; il pannello elenca ogni attività con fasi e barra.
import { ListChecks } from "lucide-react"

import TaskProgress from "@/components/Tasks/TaskProgress"
import { useActiveTasks } from "@/components/Tasks/useActiveTasks"
import { Button } from "@/components/ui/button"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import { Ring } from "@/components/ui/progress"

export default function ActivityButton() {
  const { list, running, finished, clearFinished } = useActiveTasks()
  const count = running.length
  const average = count
    ? running.reduce((sum, t) => sum + (t.progress ?? 0), 0) / count
    : undefined
  const label = count
    ? `Attività in corso (${count})`
    : finished
      ? `Attività (${finished} finite)`
      : "Attività"
  return (
    <Popover onOpenChange={(open) => open && clearFinished()}>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          aria-label={label}
          className="relative"
        >
          {count ? (
            <Ring value={average} size={20} aria-hidden="true" />
          ) : (
            <ListChecks className="size-5" aria-hidden="true" />
          )}
          {count > 0 && (
            <span className="bg-primary-soft text-primary absolute -right-0.5 -top-0.5 min-w-4 rounded-sm px-1 text-[11px] font-semibold leading-4 tabular-nums">
              {count}
            </span>
          )}
          {count === 0 && finished > 0 && (
            <span className="bg-success-soft text-success absolute -right-0.5 -top-0.5 min-w-4 rounded-sm px-1 text-[11px] font-semibold leading-4 tabular-nums">
              {finished}
            </span>
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="flex w-96 flex-col gap-4">
        <div className="flex items-baseline justify-between">
          <h2 className="text-[15px] font-semibold">Attività</h2>
          <span className="text-muted-foreground text-xs">
            {count
              ? `${count} in corso`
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
