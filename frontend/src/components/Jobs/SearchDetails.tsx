// «Dettagli della ricerca» (prototipo, tasto D): il pulsante in testata e la finestra con le fasi, le fonti lette una
// per una in diretta (F16) e i comandi «Rimanda di un'ora» e «Ferma la ricerca» (F15). Compare solo con una ricerca
// attiva; la riga «Ricerca in corso» in pagina resta una sola riga, il resto sta qui.
import { useState } from "react"

import type { SearchRun } from "@/client"
import TaskProgress from "@/components/Tasks/TaskProgress"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Ring } from "@/components/ui/progress"
import SearchEvents from "./NewSearch/SearchEvents"
import {
  type Controls,
  Counts,
  postponedAt,
  type RunState,
  SearchControls,
} from "./SearchStatus"
import { isPostponed } from "./useSearchRun"

export default function SearchDetails({
  task,
  run,
  controls,
}: {
  task: RunState | null
  run?: SearchRun | null
  controls?: Controls
}) {
  const [open, setOpen] = useState(false)
  const live = run?.status === "in_corso" ? run : null
  const postponed = isPostponed(task ?? undefined)
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="secondary" aria-haspopup="dialog">
          {!postponed && (
            <Ring
              size={16}
              value={task?.progress ?? undefined}
              aria-hidden="true"
            />
          )}
          Dettagli della ricerca
        </Button>
      </DialogTrigger>
      <DialogContent
        className="top-[6%] max-w-[760px] translate-y-0 gap-0 p-0 sm:max-w-[760px]"
        aria-describedby="dettagli-ricerca-sub"
      >
        <div className="flex flex-col gap-1 border-b px-5 py-3 pr-12">
          <DialogTitle className="text-base leading-6">
            Dettagli della ricerca
          </DialogTitle>
          <DialogDescription id="dettagli-ricerca-sub" className="text-[13px]">
            {postponed
              ? `Rimandata: parte alle ${postponedAt(task)}.`
              : "Le fasi e le fonti lette, mentre la ricerca va avanti."}
          </DialogDescription>
          {live && !postponed && <Counts run={live} />}
        </div>
        <div className="flex max-h-[55vh] flex-col gap-4 overflow-y-auto px-5 py-4">
          {!postponed && <TaskProgress task={task} label="Ricerca" />}
          {controls && !postponed && (
            <SearchEvents profileId={controls.profileId} />
          )}
        </div>
        <DialogFooter className="border-t px-5 py-3 sm:items-center">
          {controls && (
            <SearchControls
              controls={controls}
              postponed={postponed}
              size="default"
            />
          )}
          <Button variant="secondary" onClick={() => setOpen(false)}>
            Chiudi
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
