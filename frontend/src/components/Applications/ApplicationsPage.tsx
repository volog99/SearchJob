// Pagina Candidature (grafica 2026-11-10 §6): testata con i conteggi, quattro viste come linguette
// (Elenco · Bacheca · Risultati · Offerte), avvisi «Serve il tuo intervento», dettaglio in un pannello laterale.
import { Link } from "@tanstack/react-router"
import { type ReactNode, useState } from "react"

import type { ApplicationOut } from "@/client"
import EmptyState from "@/components/Common/EmptyState"
import PageHeader from "@/components/Common/PageHeader"
import { PageError } from "@/components/Common/PageState"
import StatusBadge from "@/components/Common/StatusBadge"
import AddJobDialog from "@/components/Jobs/AddJobDialog"
import { Button } from "@/components/ui/button"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
} from "@/components/ui/sheet"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { plural } from "@/lib/italian"
import ApplicationDetail from "./ApplicationDetail"
import ApplicationsTable from "./ApplicationsTable"
import Board from "./Board"
import InterventionBanner from "./InterventionBanner"
import SendPreviewDialog from "./SendPreviewDialog"

export type ApplicationsView = "elenco" | "bacheca" | "risultati" | "offerte"
export const VIEWS: [ApplicationsView, string][] = [
  ["elenco", "Elenco"],
  ["bacheca", "Bacheca"],
  ["risultati", "Risultati"],
  ["offerte", "Offerte"],
]

const REPLIED = new Set(["risposta", "colloquio", "offerta", "rifiutata"])
const INTERVIEWED = new Set(["colloquio", "offerta"])

/** «N inviate · N risposte · N colloqui» per il sottotitolo. */
export function applicationsSummary(apps: ApplicationOut[]): string {
  const sent = apps.filter((a) => a.sent_at).length
  const replied = apps.filter((a) => REPLIED.has(a.status)).length
  const interviews = apps.filter((a) => INTERVIEWED.has(a.status)).length
  return [
    plural(sent, "inviata", "inviate"),
    plural(replied, "risposta", "risposte"),
    plural(interviews, "colloquio", "colloqui"),
  ].join(" · ")
}

export default function ApplicationsPage({
  profileId,
  view,
  onView,
  apps,
  loading,
  error,
  onRetry,
  open,
  onOpen,
  risultati,
  offerte,
}: {
  profileId: string
  view: ApplicationsView
  onView: (view: ApplicationsView) => void
  apps: ApplicationOut[] | undefined
  loading: boolean
  error: unknown
  onRetry: () => void
  open?: string | null
  onOpen: (id: string | null) => void
  risultati?: ReactNode
  offerte?: ReactNode
}) {
  const list = apps ?? []
  const [preview, setPreview] = useState<ApplicationOut | null>(null) // «Conferma»
  const blocked = list.filter((a) => a.status === "serve_intervento")
  const offers = list.filter((a) => a.status === "offerta")
  const opened = list.find((a) => a.id === open) ?? null
  const body = () => {
    if (view === "risultati") return risultati
    if (view === "offerte") return offerte
    if (error)
      return <PageError what="le candidature" error={error} onRetry={onRetry} />
    if (loading)
      return (
        <div className="flex flex-col gap-2" aria-busy="true">
          {Array.from({ length: 5 }, (_, i) => (
            <Skeleton key={i} className="h-11 w-full" />
          ))}
        </div>
      )
    if (list.length === 0)
      return (
        <EmptyState
          title="Nessuna candidatura ancora."
          description="Dagli Annunci, «Candidatura veloce» la prepara e la invia per te."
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
    return (
      <ApplicationsTable
        apps={list}
        profileId={profileId}
        onOpen={onOpen}
        onPreview={setPreview}
      />
    )
  }
  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        className="gap-2" // 8 px in meno sopra le linguette: a 768 px la sesta riga non tocca la barra di stato
        title="Candidature"
        subtitle={
          loading && !apps
            ? "Carico le candidature…"
            : `${applicationsSummary(list)}. Qui ci sono le candidature inviate, quelle da rivedere e quelle fatte fuori da SearchJob: ogni riga dice il prossimo passo.`
        } // mai «0 inviate» in attesa (G32)
        actions={
          <>
            <AddJobDialog profileId={profileId} initialTab="fuori" />
            <Button asChild variant="ghost">
              <Link to="/obblighi" hash="registro">
                Registro delle attività
              </Link>
            </Button>
            {offers.length > 0 && (
              <Button asChild variant="outline">
                <Link
                  to="/offerte"
                  search={{
                    ids: offers
                      .slice(0, 4)
                      .map((a) => a.id)
                      .join(","),
                  }}
                >
                  {offers.length > 1
                    ? `Confronta offerte (${Math.min(offers.length, 4)})`
                    : "Vedi l'offerta"}
                </Link>
              </Button>
            )}
          </>
        }
        tabs={
          <Tabs
            variant="underline"
            value={view}
            onValueChange={(v) => onView(v as ApplicationsView)}
          >
            <TabsList aria-label="Vista delle candidature">
              {VIEWS.map(([value, label]) => (
                <TabsTrigger key={value} value={value}>
                  {label}
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>
        }
      />
      {(view === "elenco" || view === "bacheca") &&
        blocked.map((a) => (
          <InterventionBanner
            key={a.id}
            app={a}
            profileId={profileId}
            onPreview={setPreview}
          />
        ))}
      {preview && (
        <SendPreviewDialog
          key={preview.id}
          app={preview}
          profileId={profileId}
          onClose={() => setPreview(null)}
        />
      )}
      {body()}
      <Sheet open={Boolean(opened)} onOpenChange={(v) => !v && onOpen(null)}>
        <SheetContent
          side="right"
          className="overflow-y-auto p-4 pt-12"
          data-testid="dettaglio-candidatura"
        >
          {/* intestazione visibile: si sa subito di quale annuncio si parla (G17) */}
          <div className="mb-4 flex flex-col gap-1 border-b pb-3">
            <SheetTitle className="text-lg leading-6">
              {opened?.title || "Candidatura"}
            </SheetTitle>
            <SheetDescription className="flex flex-wrap items-center gap-2">
              <span>{opened?.company || "Azienda non indicata"}</span>
              {opened && (
                <StatusBadge
                  status={opened.status}
                  selfReported={opened.self_reported}
                />
              )}
            </SheetDescription>
            {opened?.status === "anteprima" && (
              <Button
                size="sm"
                className="self-start"
                onClick={() => {
                  onOpen(null) // il pannello si chiude: la finestra non resta sotto un'altra finestra
                  setPreview(opened)
                }}
              >
                Rivedi e invia
              </Button>
            )}
          </div>
          {opened && (
            <ApplicationDetail
              key={opened.id}
              app={opened}
              profileId={profileId}
              onDeleted={() => onOpen(null)}
            />
          )}
        </SheetContent>
      </Sheet>
    </div>
  )
}
