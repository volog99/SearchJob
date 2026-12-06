// Annunci: cerca, filtri, ricerche salvate e finestra «Nuova ricerca» (ridisegno R5). Qui sta lo stato che li lega
// (quale ricerca si modifica, con quali filtri si apre la finestra); la pagina riceve i pezzi già pronti e li mette
// dove servono: «Le mie ricerche» in testata, «Cerca» e «Filtri» sulla riga dei filtri, i chip sotto.
import { type ReactNode, useState } from "react"

import type { SavedSearchOut } from "@/client"
import type { JobFilters } from "@/lib/jobFilters"
import { ActiveFilterChips, FilterMenu, SearchField } from "./JobFilterBar"
import NewSearchDialog from "./NewSearch/NewSearchDialog"
import SavedSearchesMenu from "./NewSearch/SavedSearchesMenu"

export type SearchSlots = {
  headerMenu: ReactNode
  filterBar: ReactNode
  chips: ReactNode
  dialog: ReactNode
  openNew: () => void
}

type Props = {
  profileId: string
  filters: JobFilters
  sources: string[]
  onFilters: (f: JobFilters) => void
  running: boolean
  /** La ricerca salvata in corso adesso (badge «In corso» in «Le mie ricerche»). */
  runningSavedId?: string | null
  onStart: () => void
  onStartSaved: (id: string) => void
  children: (slots: SearchSlots) => ReactNode
}

type Dialog = { editing: SavedSearchOut | null; filters?: JobFilters } | null

export default function JobsSearchBar(p: Props) {
  const [dialog, setDialog] = useState<Dialog>(null)
  return (
    <>
      {p.children({
        headerMenu: (
          <SavedSearchesMenu
            profileId={p.profileId}
            filters={p.filters}
            onApply={p.onFilters}
            onEdit={(s) => setDialog({ editing: s })}
            onNew={() => setDialog({ editing: null })}
            onRun={p.onStartSaved}
            running={p.running}
            runningId={p.runningSavedId}
          />
        ),
        filterBar: (
          <>
            <SearchField filters={p.filters} onChange={p.onFilters} />
            <FilterMenu
              filters={p.filters}
              sources={p.sources}
              onChange={p.onFilters}
              onSave={() => setDialog({ editing: null, filters: p.filters })}
            />
          </>
        ),
        chips: <ActiveFilterChips filters={p.filters} onChange={p.onFilters} />,
        dialog: (
          <NewSearchDialog
            // una finestra nuova per ogni apertura: la bozza riparte dai filtri giusti
            key={`${dialog?.editing?.id ?? "nuova"}`}
            open={dialog !== null}
            onOpenChange={(open) => {
              if (!open) setDialog(null)
            }}
            profileId={p.profileId}
            editing={dialog?.editing}
            initialFilters={dialog?.filters}
            sources={p.sources}
            running={p.running}
            onStart={p.onStart}
            onStartSaved={p.onStartSaved}
          />
        ),
        openNew: () => setDialog({ editing: null }),
      })}
    </>
  )
}
