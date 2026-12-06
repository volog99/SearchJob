// «Le mie ricerche» (F12): nome, nuovi, periodicità, ultima volta e avviso; Apri, Ripeti, Modifica, Duplica, Elimina
// (con Annulla). Un menu sopra l'elenco, non una riga di linguette: libera lo spazio per gli annunci.
import { ChevronDown } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"

import type { SavedSearchOut } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import useSavedSearches from "@/hooks/useSavedSearches"
import type { JobFilters } from "@/lib/jobFilters"
import { sameFilters } from "@/lib/jobFilters"
import { cn } from "@/lib/utils"
import { searchWhen } from "../SearchSummary"
import { frequencyLabel } from "./draft"

export const newLabel = (n: number) => (n === 1 ? "1 nuovo" : `${n} nuovi`)

/** «Ogni giorno · ultima ieri 07:00 · senza avviso» */
export function savedLine(s: SavedSearchOut, now = new Date()): string {
  const parts = [
    s.frequency === "automatica"
      ? "Con la ricerca automatica"
      : frequencyLabel(s.frequency),
    s.last_run_at ? `ultima ${searchWhen(s.last_run_at, now)}` : "mai eseguita",
  ]
  if (!s.alert) parts.push("senza avviso")
  return parts.join(" · ")
}

export default function SavedSearchesMenu({
  profileId,
  filters,
  onApply,
  onEdit,
  onNew,
  onRun,
  running,
}: {
  profileId: string
  /** Filtri della pagina: la ricerca con gli stessi filtri risulta quella aperta. */
  filters: JobFilters
  onApply: (f: JobFilters) => void
  onEdit: (s: SavedSearchOut) => void
  onNew: () => void
  onRun: (id: string) => void
  running: boolean
}) {
  const { list, create, update, duplicate, remove } =
    useSavedSearches(profileId)
  const [open, setOpen] = useState(false)
  const saved = list.data ?? []
  const news = saved.reduce((n, s) => n + (s.new_count ?? 0), 0)
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button variant="ghost" aria-haspopup="dialog">
          Le mie ricerche
          <span className="font-mono text-muted-foreground tabular-nums">
            {saved.length}
          </span>
          {news > 0 && (
            <span
              className="rounded-full bg-primary px-1.5 text-xs font-medium text-primary-foreground"
              role="img"
              aria-label={newLabel(news)}
            >
              {news}
            </span>
          )}
          <ChevronDown className="size-4" aria-hidden="true" />
        </Button>
      </PopoverTrigger>
      <PopoverContent
        align="end"
        className="w-[min(520px,calc(100vw-2rem))] p-0"
        aria-label="Le mie ricerche"
      >
        <div className="border-b px-4 py-3">
          <h2 className="text-sm font-semibold">Le mie ricerche</h2>
          <p className="text-[13px] text-muted-foreground">
            {saved.length} salvate · le ripeto da sola o quando vuoi tu
          </p>
        </div>
        <ul
          className="max-h-[420px] overflow-y-auto"
          aria-label="Ricerche salvate"
        >
          {saved.map((s) => {
            const active = sameFilters(s.filters as JobFilters, filters)
            return (
              <li
                key={s.id}
                data-testid="ricerca-salvata"
                className={cn(
                  "flex flex-col gap-2 border-b px-4 py-3 last:border-b-0",
                  active && "bg-surface-2",
                )}
              >
                <div className="flex items-baseline gap-2">
                  <span
                    className="font-medium"
                    aria-current={active ? "true" : undefined}
                  >
                    {s.name}
                  </span>
                  {(s.new_count ?? 0) > 0 && (
                    <span className="text-[13px] text-foreground-secondary">
                      {newLabel(s.new_count ?? 0)}
                    </span>
                  )}
                </div>
                <p className="text-[13px] text-muted-foreground">
                  {savedLine(s)}
                </p>
                <div className="flex flex-wrap gap-1">
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={running}
                    onClick={() => {
                      onRun(s.id)
                      setOpen(false)
                    }}
                  >
                    Ripeti
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      onApply(s.filters as JobFilters)
                      update.mutate({ id: s.id, seen: true })
                      setOpen(false)
                    }}
                  >
                    Apri
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      setOpen(false)
                      onEdit(s)
                    }}
                  >
                    Modifica
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      duplicate.mutate(s.id, {
                        onSuccess: (copy) =>
                          toast(
                            `Duplicata come «${copy.name}»: premi Modifica per cambiarla`,
                          ),
                      })
                    }
                  >
                    Duplica
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      remove.mutate(s.id, {
                        onSuccess: () =>
                          toast(`Ricerca «${s.name}» eliminata`, {
                            action: {
                              label: "Annulla",
                              onClick: () =>
                                create.mutate({
                                  name: s.name,
                                  filters: s.filters as JobFilters,
                                  frequency: s.frequency,
                                  alert: s.alert,
                                }),
                            },
                          }),
                      })
                    }
                  >
                    Elimina
                  </Button>
                </div>
              </li>
            )
          })}
          {saved.length === 0 && (
            <li className="px-4 py-4 text-sm text-muted-foreground">
              Nessuna ricerca salvata.{" "}
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  setOpen(false)
                  onNew()
                }}
              >
                Crea una ricerca
              </Button>
            </li>
          )}
        </ul>
      </PopoverContent>
    </Popover>
  )
}
