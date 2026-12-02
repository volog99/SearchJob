// Ricerche salvate come linguette sopra l'elenco (spec otto funzioni §2.3): numero di nuovi, menu con le azioni.
import { MoreHorizontal } from "lucide-react"

import type { SavedSearchOut } from "@/client"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { cn } from "@/lib/utils"

type Props = {
  saved: SavedSearchOut[]
  activeIds: Set<string>
  onOpen: (s: SavedSearchOut) => void
  onRename: (s: SavedSearchOut) => void
  onUpdate: (s: SavedSearchOut) => void
  onDelete: (s: SavedSearchOut) => void
}

export const newLabel = (n: number) => (n === 1 ? "1 nuovo" : `${n} nuovi`)

export default function SavedSearchTabs(p: Props) {
  if (!p.saved.length) return null
  return (
    <nav aria-label="Ricerche salvate" className="flex flex-wrap gap-2">
      {p.saved.map((s) => {
        const on = p.activeIds.has(s.id)
        return (
          <span
            key={s.id}
            className={cn(
              "flex items-center rounded-full border pl-3",
              on && "border-primary bg-primary/10",
            )}
          >
            <button
              type="button"
              className="flex items-center gap-2 py-1 text-sm"
              aria-current={on ? "true" : undefined}
              onClick={() => p.onOpen(s)}
            >
              {s.name}
              {(s.new_count ?? 0) > 0 && (
                <span className="rounded-full bg-primary px-1.5 text-xs font-medium text-primary-foreground">
                  {newLabel(s.new_count ?? 0)}
                </span>
              )}
            </button>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  className="size-8 rounded-full touch:size-10"
                  aria-label={`Azioni per «${s.name}»`}
                >
                  <MoreHorizontal className="size-4" aria-hidden="true" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent>
                <DropdownMenuItem onSelect={() => p.onRename(s)}>
                  Rinomina
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => p.onUpdate(s)}>
                  Aggiorna con i filtri attuali
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => p.onDelete(s)}>
                  Elimina
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </span>
        )
      })}
    </nav>
  )
}
