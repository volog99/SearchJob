// Pannello (grafica 2026-11-10 §6): intestazione a due righe, tre riquadri, poi le schede in griglia.
// Solo presentazione: i dati arrivano dalla route, così gli stati si provano senza rete.
import { Link } from "@tanstack/react-router"
import { AlertTriangle } from "lucide-react"
import type { CSSProperties } from "react"

import type {
  AgendaOut,
  DashboardOut,
  SavedSearchOut,
  SpendOut,
  TaskOut,
  TodoItem,
} from "@/client"
import { SpendTile } from "@/components/Common/AiSpend"
import EmptyState from "@/components/Common/EmptyState"
import { PageError } from "@/components/Common/PageState"
import Technical from "@/components/Common/Technical"
import Activity from "@/components/Dashboard/Activity"
import Agenda from "@/components/Dashboard/Agenda"
import Errors from "@/components/Dashboard/Errors"
import Funnel from "@/components/Dashboard/Funnel"
import Occupations from "@/components/Dashboard/Occupations"
import TodoList from "@/components/Dashboard/TodoList"
import TopJobs from "@/components/Dashboard/TopJobs"
import Totals from "@/components/Dashboard/Totals"
import Trend from "@/components/Dashboard/Trend"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { useBreadcrumbs } from "@/lib/breadcrumbs"
import { DEFAULT_VOTE_THRESHOLD } from "@/lib/vote"

export const PERIODS: [number, string][] = [
  [7, "7 giorni"],
  [30, "30 giorni"],
  [90, "90 giorni"],
  [0, "Tutto"],
]

function PeriodPicker({
  days,
  onDays,
}: {
  days: number
  onDays: (days: number) => void
}) {
  return (
    <fieldset
      className="flex gap-0.5 rounded-lg bg-muted p-[3px] text-muted-foreground" // segmentato come i filtri (G23)
      aria-label="Periodo"
    >
      {PERIODS.map(([value, label]) => (
        <button
          key={label}
          type="button"
          aria-pressed={days === value}
          onClick={() => onDays(value)}
          className={`rounded-md px-3 py-1 text-sm font-medium transition-colors touch:py-2.5 ${
            days === value
              ? "bg-surface-3 text-foreground"
              : "hover:text-foreground"
          }`}
        >
          {label}
        </button>
      ))}
    </fieldset>
  )
}

/** Segnaposto del Pannello: tre riquadri e due schede, con le misure finali. */
function DashboardSkeleton() {
  return (
    <div
      className="flex flex-col gap-6"
      aria-busy="true"
      data-testid="pannello-in-caricamento"
    >
      <span className="sr-only">Carico il Pannello…</span>
      <div className="grid gap-3 sm:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} className="h-24" />
        ))}
      </div>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Skeleton className="h-48" />
        <Skeleton className="h-48" />
      </div>
    </div>
  )
}

/** Un solo avviso in linea se manca la chiave AI (solo per chi la può aggiungere). */
function KeyWarning() {
  return (
    <div
      role="status"
      data-testid="avviso-chiave"
      className="flex flex-wrap items-center gap-x-2 gap-y-1 rounded-md border-l-[3px] border-warning bg-warning-soft px-3 py-2 text-sm text-warning"
    >
      <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
      <span>
        Manca la chiave AI: senza, l'analisi degli annunci resta ferma.
      </span>
      <Link
        to="/settings/$section"
        params={{ section: "sistema" }}
        className="font-medium underline underline-offset-4"
      >
        Aggiungi in Impostazioni
      </Link>
    </div>
  )
}

/** «Da fare oggi» non ripete colloqui e scadenze già visibili nell'agenda della stessa schermata. */
export function withoutAgenda(todo: TodoItem[], agenda?: AgendaOut) {
  if (!agenda) return todo
  const shown = [agenda.next, ...agenda.later].filter((i) => i != null)
  return todo.filter(
    (t) => !shown.some((i) => i.kind === t.kind && i.link === t.link),
  )
}

export default function DashboardView({
  data,
  loading,
  error,
  onRetry,
  days,
  onDays,
  pertinent,
  onPertinent,
  tasks,
  admin,
  saved,
  profileId = "",
  thresholdVote = DEFAULT_VOTE_THRESHOLD,
  agenda,
  spend,
}: {
  spend?: SpendOut // spesa AI del mese: quarta cella della fascia (R9, F54)
  data?: DashboardOut
  agenda?: AgendaOut // «Prossimo impegno» e «Poi, in agenda» (R9)
  saved?: SavedSearchOut[]
  profileId?: string // «Candidatura veloce» dai migliori annunci, senza passare dagli Annunci (C0d)
  loading: boolean
  error?: unknown
  onRetry: () => void
  days: number
  onDays: (days: number) => void
  pertinent: boolean
  onPertinent: (pertinent: boolean) => void
  tasks: TaskOut[]
  admin: boolean
  /** Voto da cui un annuncio è «pertinente» (impostazioni): compare nei numeri e nei migliori annunci. */
  thresholdVote?: number
}) {
  const empty =
    data && data.totals.jobs.value === 0 && data.funnel.inviate === 0
  const missingKey =
    admin && Array.isArray(data?.keys) && data.keys.length === 0
  const grid = (i: number) => ({ "--i": i }) as CSSProperties
  useBreadcrumbs([{ label: "Pannello" }])
  return (
    <div className="flex flex-col gap-6 text-sm" data-testid="dashboard">
      {/* niente titolo con la data (prototipo): la testata dice già dove sei; l'h1 resta per chi legge con la voce */}
      <header className="flex items-center justify-between gap-3">
        <h1 className="sr-only">Pannello</h1>
        <span className="text-muted-foreground text-sm">Periodo</span>
        <PeriodPicker days={days} onDays={onDays} />
      </header>
      {missingKey && <KeyWarning />}
      {loading && !data && <DashboardSkeleton />}
      {error && !data ? (
        <PageError what="il Pannello" error={error} onRetry={onRetry} />
      ) : null}
      {data && (
        <>
          <Totals
            totals={data.totals}
            days={data.trend}
            thresholdVote={thresholdVote}
            extra={<SpendTile spend={spend} />}
          />
          {empty && (
            <div data-testid="dashboard-vuota">
              <EmptyState
                title="Ancora nessun annuncio nel periodo"
                description="Il Pannello si riempie con la prima ricerca di annunci."
                action={
                  <Button asChild>
                    <Link to="/annunci">Avvia la prima ricerca</Link>
                  </Button>
                }
              />
            </div>
          )}
          {/* l'agenda a tutta larghezza sopra i migliori annunci: «Prossimo impegno» è l'informazione più urgente (prototipo) */}
          {agenda && (
            <div className="animate-list-in" style={grid(0)}>
              <Agenda agenda={agenda} />
            </div>
          )}
          {/* i migliori annunci subito sotto i numeri, a tutta larghezza, come nel prototipo (R4, critico) */}
          <div className="animate-list-in" style={grid(0)}>
            <TopJobs
              jobs={data.top_jobs}
              saved={saved}
              profileId={profileId}
              thresholdVote={thresholdVote}
            />
          </div>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2 [&>*]:min-w-0">
            <div className="animate-list-in" style={grid(1)}>
              <TodoList items={withoutAgenda(data.todo, agenda)} />
            </div>
            <div className="animate-list-in" style={grid(5)}>
              <Activity tasks={tasks} />
            </div>
            <div className="animate-list-in" style={grid(3)}>
              <Trend days={data.trend} />
            </div>
            <div className="animate-list-in" style={grid(4)}>
              <Funnel funnel={data.funnel} />
            </div>
            <div className="animate-list-in" style={grid(6)}>
              <Occupations
                data={data.occupations}
                days={days}
                pertinentOnly={pertinent}
                onToggle={onPertinent}
              />
            </div>
          </div>
          <Technical>
            <Errors items={data.errors ?? []} />
          </Technical>
        </>
      )}
    </div>
  )
}
