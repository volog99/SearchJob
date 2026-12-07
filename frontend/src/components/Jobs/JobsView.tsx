// Pagina Annunci (grafica 2026-11-10 §6): testata con riepilogo e azioni, linguette Annunci/Fonti, «Ricerca in
// corso» in cima, filtri con conteggi, elenco compatto a sinistra (7/12) e dettaglio a destra (5/12) da lg.
import { Plus } from "lucide-react"
import {
  Fragment,
  lazy,
  type ReactNode,
  Suspense,
  useCallback,
  useRef,
  useState,
} from "react"

import type { ApplicationOut, JobWithMatch, SearchRun } from "@/client"
import EmptyState from "@/components/Common/EmptyState"
import PageHeader from "@/components/Common/PageHeader"
import { PageError } from "@/components/Common/PageState"
import type { TaskState } from "@/components/Tasks/TaskProgress"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useBreadcrumbs } from "@/lib/breadcrumbs"
import { serverDate } from "@/lib/dates"
import { type JobFilters as Filters, matchesFilters } from "@/lib/jobFilters"
import { voteFromScore } from "@/lib/vote"
import AddJobDialog from "./AddJobDialog"
import { splitDiscarded } from "./discarded"
import JobDetailPanel from "./JobDetailPanel"
import JobFilters, {
  FILTER_NAMES,
  type Filter,
  filterPredicate,
} from "./JobFilters"
import JobRow, { type Posting } from "./JobRow"
import SearchButton from "./SearchButton"
import SearchDetails from "./SearchDetails"
import SearchStatus from "./SearchStatus"
import SearchSummary from "./SearchSummary"

export type JobsTab = "annunci" | "fonti" | "concorsi"

export type JobsViewProps = {
  profileId: string
  jobs: JobWithMatch[] | undefined
  loading: boolean
  error: unknown
  onRetry: () => void
  applications: ApplicationOut[]
  threshold: number
  maxMinutes?: number | null
  mansione?: string
  giorni?: number
  search: {
    running: boolean
    task: (TaskState & { run_after?: string | null }) | null
    last?: SearchRun | null
    onStart: () => void
    /** «Ferma», «Rimanda di un'ora» e «Parti ora» (F15). */
    controls?: {
      onStop: () => void
      onPostpone: () => void
      onRunNow: () => void
      busy?: boolean
    }
  }
  sources: { active: number; toFix: number }
  sourcesPanel: ReactNode
  /** Linguetta aperta all'arrivo (le notifiche sulle fonti portano a «fonti»). */
  initialTab?: JobsTab
  completeness?: ReactNode
  /** Filtri della barra (testo, luogo, tragitto, remoto, stipendio, punteggio, fonte) e la barra stessa. */
  filters?: Filters
  /** «Cerca» e «Filtri», sulla riga delle linguette. */
  filtersBar?: ReactNode
  /** Chip dei filtri attivi, sotto la riga delle linguette (nessuna riga se vuoti). */
  chipsBar?: ReactNode
  /** «Le mie ricerche», in testata. */
  headerMenu?: ReactNode
  /** «Nuova ricerca»: la finestra e il pulsante che la apre (R5). */
  newSearchDialog?: ReactNode
  onNewSearch?: () => void
  /** «Confronta (N)»: apre il confronto con gli annunci scelti (al massimo 3). */
  onCompare?: (ids: string[]) => void
  onExport?: (fmt: "xlsx" | "csv") => void
  /** Stato iniziale dall'URL e aggiornamenti verso l'URL (G13). */
  filter?: string
  selectedId?: string
  onState?: (s: { filtro?: string; annuncio?: string }) => void
}

// Leaflet pesa: la mappa si carica solo quando si sceglie «Mappa» (spec connettori e carriera §2.7)
const JobsMap = lazy(() => import("./JobsMap"))
const Concorsi = lazy(() => import("./Concorsi")) // scheda aperta di rado (T9)

function ViewSwitch({
  view,
  onChange,
}: {
  view: "elenco" | "mappa"
  onChange: (v: "elenco" | "mappa") => void
}) {
  return (
    <fieldset aria-label="Vista" className="flex gap-1">
      {(["elenco", "mappa"] as const).map((v) => (
        <Button
          key={v}
          size="sm"
          variant={view === v ? "secondary" : "ghost"}
          aria-pressed={view === v}
          onClick={() => onChange(v)}
        >
          {v === "elenco" ? "Elenco" : "Mappa"}
        </Button>
      ))}
    </fieldset>
  )
}

function OrderSelect({
  order,
  onChange,
}: {
  order: Order
  onChange: (o: Order) => void
}) {
  return (
    <select
      aria-label="Ordine"
      value={order}
      onChange={(e) => onChange(e.target.value as Order)}
      className="bg-card border-border-strong text-foreground h-8 w-44 rounded-[7px] border px-2 text-sm"
    >
      <option value="migliori">Ordine: migliori</option>
      <option value="casa">Migliori vicino a casa</option>
    </select>
  )
}

const ROW_SELECTOR = "[data-testid=riga-annuncio] button[aria-pressed]"

function LoadingRows() {
  return (
    <ul className="divide-y divide-row-divider" aria-busy="true">
      {Array.from({ length: 6 }, (_, i) => (
        <li key={i} className="flex items-center gap-3 px-3 py-2">
          <Skeleton className="size-9 rounded-[6px]" />
          <span className="flex flex-1 flex-col gap-1.5">
            <Skeleton className="h-4 w-2/3" />
            <Skeleton className="h-3 w-1/3" />
          </span>
        </li>
      ))}
    </ul>
  )
}

export const MAX_COMPARE = 3

export type Order = "migliori" | "casa"

const belowThreshold = (j: JobWithMatch, threshold: number) =>
  (j.match?.score ?? 0) < threshold

/** «Migliori»: come arriva dal server (per punteggio). «Migliori vicino a casa»: punteggio − 1 per minuto oltre i 15
 * (F9), calcolato dal server in `home_score`; a pari valore resta l'ordine per punteggio. */
export function sortJobs(jobs: JobWithMatch[], order: Order): JobWithMatch[] {
  if (order === "migliori") return jobs
  const value = (j: JobWithMatch) => j.home_score ?? j.match?.score ?? -1
  return [...jobs].sort(
    (a, b) =>
      value(b) - value(a) || (b.match?.score ?? -1) - (a.match?.score ?? -1),
  )
}

export default function JobsView(p: JobsViewProps) {
  const [tab, setTab] = useState<JobsTab>(p.initialTab ?? "annunci")
  const [view, setView] = useState<"elenco" | "mappa">("elenco")
  const [order, setOrder] = useState<Order>("migliori")
  const [filter, setFilterState] = useState<Filter>(
    (FILTER_NAMES as readonly string[]).includes(p.filter ?? "")
      ? (p.filter as Filter)
      : "Tutti",
  )
  const [selectedId, setSelectedState] = useState<string | null>(
    p.selectedId ?? null,
  )
  const onState = useRef(p.onState)
  onState.current = p.onState
  const setFilter = (f: Filter) => {
    setFilterState(f)
    onState.current?.({ filtro: f === "Tutti" ? undefined : f })
  }
  const setSelectedId = useCallback((id: string | null) => {
    setSelectedState(id)
    onState.current?.({ annuncio: id ?? undefined })
  }, [])
  const listRef = useRef<HTMLUListElement>(null)
  const [compare, setCompare] = useState<string[]>([])
  const [compareFull, setCompareFull] = useState(false)
  const toggleCompare = useCallback((id: string) => {
    setCompare((ids) => {
      if (ids.includes(id)) return ids.filter((x) => x !== id)
      if (ids.length >= MAX_COMPARE) {
        setCompareFull(true)
        return ids
      }
      setCompareFull(false)
      return [...ids, id]
    })
  }, [])

  const sent = new Map(
    p.applications
      .filter((a) => a.status !== "serve_intervento" || a.sent_at)
      .map((a) => [a.job_id, a.status]),
  )
  const usable = (p.jobs ?? []).filter(
    (j) => !(j.match?.excluded_reasons ?? []).length && j.job.active !== false,
  )
  const scope: Filters = {
    mansione: p.mansione,
    giorni: p.giorni,
    ...p.filters,
    minuti: p.filters?.minuti ?? p.maxMinutes ?? undefined, // «entro N minuti» delle preferenze, se la barra non lo dice
  }
  const inScope = (j: JobWithMatch) =>
    matchesFilters(
      {
        source: j.job.source,
        created_at: serverDate(j.job.created_at ?? "1970-01-01").toISOString(),
        occupation_label: j.job.occupation_label,
        data: j.job.data,
        score: j.match?.score,
        commute_minutes: j.commute_minutes,
      },
      scope,
    )
  const { shown, discarded } = splitDiscarded(
    usable.filter(inScope),
    filter === "Scartati",
  )
  const counts = Object.fromEntries(
    FILTER_NAMES.map((f) => [
      f,
      f === "Scartati"
        ? discarded.length
        : splitDiscarded(usable.filter(inScope), false).shown.filter(
            filterPredicate(f, p.threshold),
          ).length,
    ]),
  ) as Record<Filter, number>
  const thresholdVote = voteFromScore(p.threshold)
  const visible = sortJobs(
    shown.filter(filterPredicate(filter, p.threshold)),
    order,
  )
  const selected = visible.find((j) => j.job.id === selectedId) ?? null
  useBreadcrumbs([
    { label: "Annunci", to: "/annunci" },
    ...(selected
      ? [{ label: (selected.job.data as Posting).title ?? "Annuncio" }]
      : []),
  ])

  const select = useCallback(
    (id: string) => setSelectedId(id || null),
    [setSelectedId],
  )

  const close = useCallback(() => {
    const id = selectedId
    setSelectedId(null)
    if (id)
      listRef.current
        ?.querySelector<HTMLButtonElement>(`[data-job-id="${id}"] button`)
        ?.focus()
  }, [selectedId, setSelectedId])

  const onKeyDown = (e: React.KeyboardEvent<HTMLUListElement>) => {
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return
    const rows = Array.from(
      listRef.current?.querySelectorAll<HTMLButtonElement>(ROW_SELECTOR) ?? [],
    )
    const i = rows.indexOf(e.target as HTMLButtonElement)
    if (i < 0) return
    e.preventDefault()
    rows[
      Math.max(
        0,
        Math.min(rows.length - 1, i + (e.key === "ArrowDown" ? 1 : -1)),
      )
    ]?.focus()
  }

  const empty = !p.loading && !p.error && usable.length === 0

  return (
    <div className="flex flex-col text-sm">
      <PageHeader
        className="mb-3 gap-2"
        compact
        title="Annunci"
        subtitle={<SearchSummary run={p.search.last} />}
        actions={
          <>
            {p.search.running && (
              <SearchDetails
                task={p.search.task}
                run={p.search.last}
                controls={
                  p.search.controls
                    ? { profileId: p.profileId, ...p.search.controls }
                    : undefined
                }
              />
            )}
            {p.headerMenu}
            {p.onNewSearch && (
              <Button variant="outline" onClick={p.onNewSearch}>
                <Plus className="size-4" aria-hidden="true" />
                Nuova ricerca
              </Button>
            )}
            <AddJobDialog profileId={p.profileId} />
            <SearchButton
              running={p.search.running}
              onStart={p.search.onStart}
            />
          </>
        }
        tabs={
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <Tabs
              variant="underline"
              value={tab}
              onValueChange={(v) => setTab(v as typeof tab)}
            >
              <TabsList>
                <TabsTrigger value="annunci">Annunci</TabsTrigger>
                <TabsTrigger value="fonti">
                  Fonti · {p.sources.active} attive
                  {p.sources.toFix > 0 && (
                    <span
                      className="ml-1 inline-block size-2 rounded-full bg-destructive"
                      role="img"
                      aria-label={`${p.sources.toFix} da sistemare`}
                    />
                  )}
                </TabsTrigger>
                <TabsTrigger value="concorsi">Concorsi</TabsTrigger>
              </TabsList>
            </Tabs>
            {tab === "annunci" && (
              <span className="flex flex-wrap items-center gap-2">
                {p.filtersBar}
              </span>
            )}
          </div>
        }
      />
      {tab === "fonti" ? (
        p.sourcesPanel
      ) : tab === "concorsi" ? (
        <Suspense fallback={<Skeleton className="h-40 rounded-[10px]" />}>
          <Concorsi profileId={p.profileId} />
        </Suspense>
      ) : (
        <div className="flex flex-col gap-3">
          {p.search.running && (
            <SearchStatus
              task={p.search.task}
              run={p.search.last}
              controls={
                p.search.controls
                  ? { profileId: p.profileId, ...p.search.controls }
                  : undefined
              }
            />
          )}
          {p.error ? (
            <PageError what="gli annunci" error={p.error} onRetry={p.onRetry} />
          ) : empty ? (
            <>
              {p.completeness}
              <JobFilters
                filter={filter}
                counts={counts}
                onChange={setFilter}
                onExport={p.onExport}
              />
              {p.chipsBar}
              <EmptyState
                title="Nessun annuncio ancora."
                description="Premi «Avvia ricerca» o aggiungi un annuncio che hai trovato."
              />
            </>
          ) : (
            <>
              <JobFilters
                filter={filter}
                counts={counts}
                onChange={setFilter}
                onExport={p.onExport}
              >
                <OrderSelect order={order} onChange={setOrder} />
                <ViewSwitch view={view} onChange={setView} />
              </JobFilters>
              {p.chipsBar}
              <div className="grid gap-4 lg:grid-cols-12">
                <div className="min-w-0 lg:col-span-7">
                  {view === "mappa" ? (
                    <Suspense
                      fallback={
                        <Skeleton className="h-[420px] rounded-[10px]" />
                      }
                    >
                      <JobsMap
                        profileId={p.profileId}
                        jobs={visible}
                        maxMinutes={p.maxMinutes}
                        selectedId={selectedId}
                        onSelect={select}
                      />
                    </Suspense>
                  ) : p.loading ? (
                    <LoadingRows />
                  ) : visible.length === 0 ? (
                    <EmptyState
                      title={
                        filter === "Scartati"
                          ? "Nessun annuncio scartato."
                          : "Nessun annuncio con questo filtro."
                      }
                    />
                  ) : (
                    <ul
                      ref={listRef}
                      aria-label="Annunci"
                      onKeyDown={onKeyDown}
                      className="divide-y divide-row-divider rounded-[10px] border bg-card lg:max-h-[calc(100dvh-300px)] lg:overflow-y-auto animate-list-in"
                    >
                      {visible.map((item, i) => (
                        <Fragment key={item.job.id}>
                          {order === "migliori" &&
                            filter !== "Scartati" &&
                            belowThreshold(item, p.threshold) &&
                            i > 0 &&
                            !belowThreshold(visible[i - 1], p.threshold) && (
                              <li
                                data-testid="separatore-soglia"
                                className="bg-surface-2 text-muted-foreground px-3 py-1.5 text-xs font-medium"
                              >
                                Sotto il voto {thresholdVote}
                              </li>
                            )}
                          <JobRow
                            item={item}
                            selected={item.job.id === selectedId}
                            applied={sent.get(item.job.id ?? "")}
                            onSelect={select}
                            compared={compare.includes(item.job.id ?? "")}
                            onCompare={p.onCompare ? toggleCompare : undefined}
                            homeOrder={order === "casa"}
                          />
                        </Fragment>
                      ))}
                    </ul>
                  )}
                </div>
                <div className="min-w-0 lg:col-span-5">
                  {!selected && p.completeness}
                  <JobDetailPanel
                    item={selected}
                    profileId={p.profileId}
                    threshold={p.threshold}
                    applied={sent.get(selected?.job.id ?? "")}
                    discarded={filter === "Scartati"}
                    onClose={close}
                  />
                </div>
              </div>
            </>
          )}
        </div>
      )}
      {p.newSearchDialog}
      {p.onCompare && compare.length > 0 && (
        <section
          aria-label="Confronto"
          className="sticky bottom-4 z-10 mx-auto mt-4 flex items-center gap-3 rounded-xl border bg-card px-4 py-2 shadow-lg"
        >
          <span className="text-sm">
            {compare.length === 1
              ? "1 annuncio scelto: scegline almeno un altro"
              : `${compare.length} annunci scelti`}
            {compareFull && ` (al massimo ${MAX_COMPARE})`}
          </span>
          <Button
            variant="secondary"
            disabled={compare.length < 2}
            onClick={() => p.onCompare?.(compare)}
          >
            Confronta ({compare.length})
          </Button>
          <Button
            variant="ghost"
            onClick={() => {
              setCompare([])
              setCompareFull(false)
            }}
          >
            Annulla
          </Button>
        </section>
      )}
    </div>
  )
}
