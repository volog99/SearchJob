// Pagina Candidature (prototipo `P.candidature`, R8b): testata con il riepilogo, linguette con contatore (Tutte, Da fare
// entro domani, In attesa di risposta, Chiuse), poi due colonne che scorrono da sole: l'elenco a sinistra, la candidatura
// scelta a destra. «Bacheca» è una seconda vista, sempre tra le linguette di vista.
import { Link } from "@tanstack/react-router"
import { useState } from "react"

import { type ApplicationOut, ApplicationsService } from "@/client"
import EmptyState from "@/components/Common/EmptyState"
import PageHeader from "@/components/Common/PageHeader"
import { PageError } from "@/components/Common/PageState"
import AddJobDialog from "@/components/Jobs/AddJobDialog"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
} from "@/components/ui/sheet"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { formatWhen } from "@/lib/dates"
import { runDownload, saveBlob } from "@/lib/download"
import ApplicationPane from "./ApplicationPane"
import ApplicationsTable from "./ApplicationsTable"
import Board from "./Board"
import SendPreviewDialog from "./SendPreviewDialog"
import { countBy, FILTERS, type Filter, inFilter, summaryLine } from "./views"

function exportApplications(profileId: string, fmt: "xlsx" | "csv") {
  return runDownload(`candidature:${fmt}`, async () => {
    const res = await ApplicationsService.exportApplicationsFile({
      path: { profile_id: profileId },
      query: { fmt },
      responseType: "blob",
    })
    saveBlob(res.data, `candidature.${fmt}`)
  })
}

export type ApplicationsView = "elenco" | "bacheca"

export default function ApplicationsPage({
  profileId,
  view,
  onView,
  filter,
  onFilter,
  apps,
  loading,
  error,
  onRetry,
  open,
  onOpen,
}: {
  profileId: string
  view: ApplicationsView
  onView: (view: ApplicationsView) => void
  filter: Filter
  onFilter: (filter: Filter) => void
  apps: ApplicationOut[] | undefined
  loading: boolean
  error: unknown
  onRetry: () => void
  open?: string | null
  onOpen: (id: string | null) => void
}) {
  const list = apps ?? []
  const [preview, setPreview] = useState<ApplicationOut | null>(null) // «Controlla e invia»
  const counts = countBy(list)
  const offers = list.filter((a) => a.status === "offerta")
  const shown = list.filter((a) => inFilter(a, filter))
  // a destra c'è sempre una candidatura: quella dell'indirizzo, se è in questa vista, altrimenti la prima
  const selected = shown.find((a) => a.id === open) ?? shown[0] ?? null
  const opened = list.find((a) => a.id === open) ?? null // Bacheca: il pannello si apre sopra
  const pane = (app: ApplicationOut) => (
    <ApplicationPane
      key={app.id}
      app={app}
      profileId={profileId}
      measure={app.id === open}
      onPreview={(a) => {
        onOpen(null)
        setPreview(a)
      }}
      onDeleted={() => onOpen(null)}
    />
  )

  const skeleton = (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_380px]">
      <div className="flex flex-col gap-2" aria-busy="true">
        {Array.from({ length: 6 }, (_, i) => (
          <Skeleton key={i} className="h-12 w-full" />
        ))}
      </div>
      <Skeleton className="hidden h-64 w-full lg:block" />
    </div>
  )

  const body = () => {
    if (error)
      return <PageError what="le candidature" error={error} onRetry={onRetry} />
    if (loading) return skeleton
    if (list.length === 0)
      return (
        <EmptyState
          title="Nessuna candidatura"
          description="Le candidature che prepari o segni compaiono qui, con il prossimo passo di ognuna."
          action={
            <div className="flex flex-wrap items-center justify-center gap-2">
              <AddJobDialog
                profileId={profileId}
                label="Aggiungi una candidatura"
                initialTab="fuori"
              />
              <Button asChild>
                <Link to="/annunci">Vai agli annunci</Link>
              </Button>
            </div>
          }
        />
      )
    if (view === "bacheca")
      return (
        <div data-testid="vista-bacheca">
          <Board
            profileId={profileId}
            apps={list}
            onOpen={onOpen}
            onPreview={setPreview}
          />
        </div>
      )
    if (filter === "da_solo" && shown.length === 0)
      return (
        <EmptyState
          title="Nessuna candidatura inviata da solo"
          description="Qui compaiono quelle che SearchJob invia senza chiedere, quando «Invia senza chiedere» è acceso."
          action={
            <Button asChild variant="outline">
              <Link to="/settings/$section" params={{ section: "candidature" }}>
                Apri le impostazioni
              </Link>
            </Button>
          }
        />
      )
    return (
      <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[minmax(0,1fr)_380px]">
        <ApplicationsTable
          apps={shown}
          selectedId={selected?.id ?? null}
          onSelect={(id) => onOpen(id)}
          footer={
            offers.length > 1 && (
              <Link
                to="/offerte"
                search={{
                  ids: offers
                    .slice(0, 4)
                    .map((a) => a.id)
                    .join(","),
                }}
                className="underline underline-offset-4"
              >
                Confronta offerte ({Math.min(offers.length, 4)})
              </Link>
            )
          }
        />
        <aside
          aria-label="Candidatura selezionata"
          className="min-h-0 overflow-y-auto rounded-[10px] border bg-card"
        >
          {selected ? (
            pane(selected)
          ) : (
            <p className="p-6 text-center text-sm text-muted-foreground">
              Nessuna candidatura in questa vista.
            </p>
          )}
        </aside>
      </div>
    )
  }

  const fixed = view === "elenco" && !loading && !error && list.length > 0
  return (
    <div
      className={
        fixed
          ? "flex flex-col gap-4 lg:h-[calc(100dvh-8.5rem)]"
          : "flex flex-col gap-4"
      }
    >
      <PageHeader
        className="mb-0 gap-2"
        title="Candidature"
        subtitle={
          loading && !apps
            ? "Carico le candidature…"
            : summaryLine(list, formatWhen) // mai «0 inviate» in attesa (G32)
        }
        actions={
          <>
            <Button asChild variant="outline">
              <Link to="/annunci">Candidati da un annuncio</Link>
            </Button>
            <AddJobDialog profileId={profileId} initialTab="fuori" />
            {list.length > 0 && (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="ghost">Esporta</Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem
                    onSelect={() => exportApplications(profileId, "xlsx")}
                  >
                    Excel
                  </DropdownMenuItem>
                  <DropdownMenuItem
                    onSelect={() => exportApplications(profileId, "csv")}
                  >
                    CSV
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            )}
          </>
        }
        tabs={
          <div className="flex flex-wrap items-center justify-between gap-2 border-b">
            <Tabs
              variant="underline"
              value={filter}
              onValueChange={(v) => onFilter(v as Filter)}
              className="-mb-px"
            >
              <TabsList aria-label="Quali candidature">
                {FILTERS.map(([value, label]) => (
                  <TabsTrigger key={value} value={value}>
                    {label}{" "}
                    <span className="font-mono text-[13px] text-muted-foreground tabular-nums">
                      {counts[value]}
                    </span>
                  </TabsTrigger>
                ))}
              </TabsList>
            </Tabs>
            <div className="flex flex-wrap items-center gap-3">
              <Link
                to="/obblighi"
                hash="registro"
                className="text-foreground-secondary hover:text-foreground text-sm underline underline-offset-4"
              >
                Registro delle attività
              </Link>
              <Tabs
                value={view}
                onValueChange={(v) => onView(v as ApplicationsView)}
              >
                <TabsList aria-label="Vista delle candidature">
                  <TabsTrigger value="elenco">Elenco</TabsTrigger>
                  <TabsTrigger value="bacheca">Bacheca</TabsTrigger>
                </TabsList>
              </Tabs>
            </div>
          </div>
        }
      />
      {body()}
      {preview && (
        <SendPreviewDialog
          key={preview.id}
          app={preview}
          profileId={profileId}
          onClose={() => setPreview(null)}
        />
      )}
      {/* Bacheca: il dettaglio di una scheda si apre in un pannello a lato */}
      <Sheet
        open={view === "bacheca" && Boolean(opened)}
        onOpenChange={(v) => !v && onOpen(null)}
      >
        <SheetContent
          side="right"
          className="overflow-y-auto p-0 pt-10"
          data-testid="pannello-candidatura"
        >
          <SheetTitle className="sr-only">
            {opened?.title || "Candidatura"}
          </SheetTitle>
          <SheetDescription className="sr-only">
            {opened?.company || "Azienda non indicata"}
          </SheetDescription>
          {opened && pane(opened)}
        </SheetContent>
      </Sheet>
    </div>
  )
}
