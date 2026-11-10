import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"

import { useState } from "react"

import {
  ApplicationsService,
  AppSettingsService,
  JobsService,
  type JobWithMatch,
  ProfileDataService,
} from "@/client"
import EmptyState from "@/components/Common/EmptyState"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import AddJobDialog from "@/components/Jobs/AddJobDialog"
import { splitDiscarded } from "@/components/Jobs/discarded"
import JobCard from "@/components/Jobs/JobCard"
import SearchButton from "@/components/Jobs/SearchButton"
import SearchSummary from "@/components/Jobs/SearchSummary"
import useSearchRun from "@/components/Jobs/useSearchRun"
import SourcesTab, { useSources } from "@/components/Sources/SourcesTab"
import { NEEDS_FIX } from "@/components/Sources/sourceLabels"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useActiveProfile from "@/hooks/useActiveProfile"
import { saveBlob } from "@/lib/download"

async function exportJobs(profileId: string, fmt: "xlsx" | "csv") {
  const res = await JobsService.exportJobsFile({
    path: { profile_id: profileId },
    query: { fmt },
    responseType: "blob",
  })
  saveBlob(res.data, `annunci.${fmt}`)
}

type AnnunciSearch = { mansione?: string; giorni?: number }

export const Route = createFileRoute("/_layout/annunci")({
  component: Annunci,
  validateSearch: (search: Record<string, unknown>): AnnunciSearch => ({
    mansione: typeof search.mansione === "string" ? search.mansione : undefined,
    giorni: Number(search.giorni) > 0 ? Number(search.giorni) : undefined,
  }),
  head: () => ({ meta: [{ title: "Annunci - SearchJob" }] }),
})

let THRESHOLD = 70 // aggiornata dalle impostazioni (AppSettings) al caricamento della pagina
const FILTERS = {
  Tutti: () => true,
  "Sopra soglia": (j: JobWithMatch) => (j.match?.score ?? 0) >= THRESHOLD,
  Nuovi: (j: JobWithMatch) => (j.match?.status ?? "nuovo") === "nuovo",
  Salvati: (j: JobWithMatch) => j.match?.status === "salvato",
  Scartati: () => true, // lo stato lo sceglie splitDiscarded
} as const
type Filter = keyof typeof FILTERS

function Annunci() {
  const { active, isLoading, isError } = useActiveProfile()
  const { mansione, giorni } = Route.useSearch() // dalla Dashboard: annunci di una mansione nel periodo
  const [filter, setFilter] = useState<Filter>("Tutti")
  const appSettings = useQuery({
    queryKey: ["app-settings"],
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
  })
  THRESHOLD = appSettings.data?.score_threshold ?? 70
  const id = active?.id ?? ""
  const search = useSearchRun(id)
  const sourcesList = useSources(id).data ?? []
  const activeSources = sourcesList.filter((s) => s.status === "attiva").length
  const sourcesToFix = sourcesList.filter((s) =>
    NEEDS_FIX.has(s.status ?? ""),
  ).length
  const prefs = useQuery({
    queryKey: ["profile", id, "preferences"],
    queryFn: () =>
      ProfileDataService.dataGetPreferences({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  const jobs = useQuery({
    queryKey: ["jobs", id],
    queryFn: () =>
      JobsService.listJobs({ path: { profile_id: id } }).then((r) => r.data),
    enabled: Boolean(id),
  })
  const apps = useQuery({
    queryKey: ["applications", id],
    queryFn: () =>
      ApplicationsService.listApplications({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="Con il profilo SearchJob cerca gli annunci adatti a te e li valuta."
      />
    )
  const sent = new Map(
    (apps.data ?? [])
      .filter((a) => a.status !== "serve_intervento" || a.sent_at)
      .map((a) => [a.job_id, a.status]),
  )
  const { shown, discarded } = splitDiscarded(
    (jobs.data ?? []).filter(
      (j) =>
        !(j.match?.excluded_reasons ?? []).length && j.job.active !== false,
    ),
    filter === "Scartati",
  )
  const since = giorni ? Date.now() - giorni * 86_400_000 : 0
  const maxMinutes = prefs.data?.max_travel_minutes // «entro N minuti»: senza tempo calcolato resta visibile
  const visible = shown.filter(
    (j) =>
      FILTERS[filter](j) &&
      (!maxMinutes ||
        j.commute_minutes == null ||
        j.commute_minutes <= maxMinutes) &&
      (!mansione || j.job.occupation_label === mansione) &&
      (!since || new Date(j.job.created_at ?? 0).getTime() >= since),
  )
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Annunci</h1>
          <p className="text-muted-foreground">
            Avvia la ricerca o incolla un annuncio: lo analizziamo e ti diciamo
            quanto è adatto a te.
          </p>
        </div>
        <SearchButton
          running={search.running}
          onStart={() => search.start.mutate()}
        />
      </div>
      <Tabs defaultValue="annunci">
        <TabsList>
          <TabsTrigger value="annunci">Annunci</TabsTrigger>
          <TabsTrigger value="fonti">
            Fonti · {activeSources} attive
            {sourcesToFix > 0 && (
              <span
                className="ml-1 inline-block size-2 rounded-full bg-destructive"
                role="img"
                aria-label={`${sourcesToFix} da sistemare`}
              />
            )}
          </TabsTrigger>
        </TabsList>
        <TabsContent value="annunci" className="flex flex-col gap-6 pt-4">
          <SearchSummary
            profileId={id}
            running={search.running}
            task={search.task}
            run={search.last}
          />
          <AddJobDialog profileId={id} />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-xl font-semibold">
              Annunci proposti{mansione ? ` · ${mansione}` : ""}
            </h2>
            <span className="flex gap-2">
              {(["xlsx", "csv"] as const).map((fmt) => (
                <Button
                  key={fmt}
                  size="sm"
                  variant="outline"
                  onClick={() => exportJobs(id, fmt)}
                >
                  Scarica {fmt === "xlsx" ? "Excel" : "CSV"}
                </Button>
              ))}
            </span>
            <Tabs value={filter} onValueChange={(v) => setFilter(v as Filter)}>
              <TabsList>
                {Object.keys(FILTERS).map((f) => (
                  <TabsTrigger key={f} value={f}>
                    {f === "Scartati" ? `${f} (${discarded.length})` : f}
                  </TabsTrigger>
                ))}
              </TabsList>
            </Tabs>
          </div>
          {visible.length === 0 &&
            (filter === "Scartati" ? (
              <EmptyState title="Nessun annuncio scartato." />
            ) : (
              <EmptyState
                title="Nessun annuncio ancora."
                description="Premi «Avvia ricerca» o incolla un annuncio che hai trovato."
              />
            ))}
          {visible.map((item) => (
            <JobCard
              key={item.job.id}
              item={item}
              profileId={id}
              applied={sent.get(item.job.id ?? "")}
              discarded={filter === "Scartati"}
            />
          ))}
        </TabsContent>
        <TabsContent value="fonti" className="pt-4">
          <SourcesTab profileId={id} />
        </TabsContent>
      </Tabs>
    </div>
  )
}
