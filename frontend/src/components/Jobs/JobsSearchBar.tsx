// Annunci: ricerche salvate + barra dei filtri (spec otto funzioni §2.3). La ricerca attiva è quella con gli
// stessi filtri dell'URL; aprirla azzera i suoi «nuovi».
import { useState } from "react"

import type { SavedSearchOut } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import useSavedSearches from "@/hooks/useSavedSearches"
import { type JobFilters, sameFilters } from "@/lib/jobFilters"
import JobFilterBar from "./JobFilterBar"
import SavedSearchTabs from "./SavedSearchTabs"

type Props = {
  profileId: string
  filters: JobFilters
  sources: string[]
  onFilters: (f: JobFilters) => void
}

export default function JobsSearchBar(p: Props) {
  const { list, create, update, remove } = useSavedSearches(p.profileId)
  const { showSuccessToast } = useCustomToast()
  const [renaming, setRenaming] = useState<SavedSearchOut | null>(null)
  const [name, setName] = useState("")
  const saved = list.data ?? []
  const active = new Set(
    // tutte quelle con gli stessi filtri dell'URL
    saved
      .filter((s) => sameFilters(s.filters as JobFilters, p.filters))
      .map((s) => s.id),
  )
  return (
    <div className="flex flex-col gap-3">
      <SavedSearchTabs
        saved={saved}
        activeIds={active}
        onOpen={(s) => {
          p.onFilters(s.filters as JobFilters)
          update.mutate({ id: s.id, seen: true })
        }}
        onRename={(s) => {
          setName(s.name)
          setRenaming(s)
        }}
        onUpdate={(s) =>
          update.mutate(
            { id: s.id, filters: p.filters },
            { onSuccess: () => showSuccessToast("Ricerca aggiornata") },
          )
        }
        onDelete={(s) =>
          remove.mutate(s.id, {
            onSuccess: () => showSuccessToast("Ricerca eliminata"),
          })
        }
      />
      <JobFilterBar
        filters={p.filters}
        sources={p.sources}
        onChange={p.onFilters}
        saving={create.isPending}
        onSave={(n) =>
          create.mutate(
            { name: n, filters: p.filters },
            { onSuccess: () => showSuccessToast("Ricerca salvata") },
          )
        }
      />
      <Dialog open={renaming !== null} onOpenChange={() => setRenaming(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Rinomina ricerca</DialogTitle>
          </DialogHeader>
          <form
            className="flex flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault()
              if (renaming && name.trim())
                update.mutate({ id: renaming.id, name: name.trim() })
              setRenaming(null)
            }}
          >
            <Label htmlFor="rinomina-ricerca">Nome</Label>
            <Input
              id="rinomina-ricerca"
              value={name}
              maxLength={80}
              onChange={(e) => setName(e.target.value)}
            />
            <DialogFooter>
              <Button type="submit" disabled={!name.trim()}>
                Salva
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  )
}
