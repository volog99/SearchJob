import { useQuery } from "@tanstack/react-query"
import type { ColumnDef } from "@tanstack/react-table"
import { useState } from "react"

import { CompaniesService, type CompanyRow } from "@/client"
import {
  DataTable,
  type DataTableFeatures,
} from "@/components/Common/DataTable"
import EmptyState from "@/components/Common/EmptyState"
import QueryState from "@/components/Common/QueryState"
import { SPLIT_FROM } from "@/components/Contacts/contactRows"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet"
import { useWidthBelow } from "@/hooks/useMobile"
import { K } from "@/lib/queryKeys"
import CompanyCard from "./CompanyCard"
import {
  findRow,
  lastContactText,
  matchesQuery,
  matchesTab,
  type Order,
  type OverviewTab,
  sortRows,
} from "./overview"

const num = (n: number) => (
  <span className={n ? "font-mono" : "text-muted-foreground font-mono"}>
    {n}
  </span>
)

const columns: ColumnDef<DataTableFeatures, CompanyRow>[] = [
  {
    id: "azienda",
    header: "Azienda",
    cell: ({ row: { original: r } }) => (
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span className="truncate font-medium">{r.name}</span>
          {r.excluded && <Badge variant="destructive">Esclusa</Badge>}
          {r.agency?.overdue && <Badge variant="outline">Da richiamare</Badge>}
        </div>
        <div className="text-muted-foreground truncate text-xs">
          {[r.sector, r.municipality].filter(Boolean).join(" · ") || "—"}
        </div>
      </div>
    ),
  },
  {
    id: "annunci",
    header: "Annunci",
    cell: ({ row: { original: r } }) => num(r.jobs.length),
  },
  {
    id: "candidature",
    header: "Candidature",
    cell: ({ row: { original: r } }) => num(r.applications.length),
  },
  {
    id: "ultimo",
    header: "Ultimo contatto",
    cell: ({ row: { original: r } }) => (
      <span
        className={`font-mono text-sm ${r.last_contact ? "" : "text-muted-foreground"}`}
      >
        {lastContactText(r)}
      </span>
    ),
  },
]

/** Elenco delle aziende a sinistra e scheda a destra: annunci, candidature e contatti per azienda (R10a). */
export default function CompanyOverview({
  profileId,
  tab,
  filter,
  selected,
  onSelect,
}: {
  profileId: string
  tab: OverviewTab
  filter: string
  /** Nome o id dell'azienda indicato da un link (`?c=`). */
  selected?: string
  onSelect: (key: string) => void
}) {
  const [order, setOrder] = useState<Order>("nome")
  const split = !useWidthBelow(SPLIT_FROM)
  // sotto lo split la scheda sta in un pannello laterale, come in Contatti: il clic su una riga si vede subito
  const [opened, setOpened] = useState<string>()
  const [closedKey, setClosedKey] = useState<string>()
  const overview = useQuery({
    queryKey: [K.companyOverview, profileId],
    queryFn: () =>
      CompaniesService.companiesOverview({
        path: { profile_id: profileId },
      }).then((r) => r.data),
  })
  const all = overview.data ?? []
  const rows = sortRows(
    all.filter((r) => matchesTab(r, tab) && matchesQuery(r, filter)),
    order,
  )
  // il link può indicare un'azienda che la linguetta o il filtro nascondono: la si mostra comunque
  const wanted = findRow(all, selected)
  // un link a un'azienda che non c'è non mostra un'altra azienda al suo posto
  const missing = Boolean(selected?.trim()) && !wanted
  const sel = selected?.trim() ? wanted : rows[0]
  const panelKey = opened ?? wanted?.key
  const panelRow = panelKey ? findRow(all, panelKey) : undefined
  return (
    <QueryState
      what="le aziende"
      loading={overview.isLoading}
      error={overview.error}
      onRetry={() => overview.refetch()}
    >
      {all.length === 0 ? (
        <div data-testid="aziende-vuote">
          <EmptyState
            title="Ancora nessuna azienda."
            description="Compaiono quando un annuncio, una candidatura, un contatto o un'agenzia ne parla. Per cercarne di nuove usa «Trova»."
          />
        </div>
      ) : (
        <div
          className={
            split
              ? "grid grid-cols-[minmax(0,5fr)_minmax(0,4fr)] gap-4"
              : "grid gap-4"
          }
        >
          <section aria-label="Elenco delle aziende" className="min-w-0">
            {missing && (
              <p role="status" className="text-muted-foreground mb-2 text-sm">
                Non trovo l'azienda «{selected}» tra quelle del profilo:
                scegline una dall'elenco.
              </p>
            )}
            <div className="mb-2 flex items-center justify-between gap-2 text-sm">
              <span className="text-muted-foreground">
                {rows.length} di {all.length}
              </span>
              <Button
                size="sm"
                variant="outline"
                aria-pressed={order === "ultimo"}
                onClick={() => setOrder(order === "ultimo" ? "nome" : "ultimo")}
              >
                Ordine: {order === "ultimo" ? "ultimo contatto" : "nome"}
              </Button>
            </div>
            {rows.length === 0 ? (
              <EmptyState
                title={
                  filter.trim()
                    ? `Nessuna azienda con «${filter.trim()}».`
                    : "Nessuna azienda in questa vista."
                }
              />
            ) : (
              <DataTable
                columns={columns}
                data={rows}
                listBelow={768}
                isSelected={(r) => r.key === sel?.key}
                pageSize={500}
                onRowClick={(r) => {
                  setClosedKey(undefined)
                  setOpened(r.key)
                  onSelect(r.key)
                }}
              />
            )}
          </section>
          {split && sel && (
            <CompanyCard key={sel.key} row={sel} profileId={profileId} />
          )}
        </div>
      )}
      {!split && (
        <Sheet
          open={Boolean(panelRow) && panelKey !== closedKey}
          onOpenChange={(o) => {
            if (o) return
            setClosedKey(panelKey)
            setOpened(undefined)
          }}
        >
          <SheetContent
            className="w-full overflow-y-auto p-0 sm:max-w-lg"
            aria-describedby={undefined}
          >
            <SheetTitle className="sr-only">Scheda dell'azienda</SheetTitle>
            {panelRow && (
              <CompanyCard
                key={panelRow.key}
                row={panelRow}
                profileId={profileId}
                inPanel
              />
            )}
          </SheetContent>
        </Sheet>
      )}
    </QueryState>
  )
}
