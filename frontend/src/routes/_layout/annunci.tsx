import { useQuery } from "@tanstack/react-query"
import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useEffect, useRef } from "react"

import {
  ApplicationsService,
  AppSettingsService,
  JobsService,
  ProfileDataService,
} from "@/client"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import JobsSearchBar from "@/components/Jobs/JobsSearchBar"
import JobsView from "@/components/Jobs/JobsView"
import useSearchRun from "@/components/Jobs/useSearchRun"
import CompletenessWarning from "@/components/Profile/CompletenessWarning"
import SourcesTab, { useSources } from "@/components/Sources/SourcesTab"
import { NEEDS_FIX } from "@/components/Sources/sourceLabels"
import useActiveProfile from "@/hooks/useActiveProfile"
import { runDownload, saveBlob } from "@/lib/download"
import { type JobFilters, readFilters } from "@/lib/jobFilters"
import { K, profileKey } from "@/lib/queryKeys"
import { DEFAULT_VOTE_THRESHOLD, minScoreForVote } from "@/lib/vote"

function exportJobs(profileId: string, fmt: "xlsx" | "csv") {
  return runDownload(`annunci:${fmt}`, async () => {
    const res = await JobsService.exportJobsFile({
      path: { profile_id: profileId },
      query: { fmt },
      responseType: "blob",
    })
    saveBlob(res.data, `annunci.${fmt}`)
  })
}

// filtro e annuncio aperto nell'URL: ricarica e «Indietro» li tengono (G13)
type AnnunciSearch = JobFilters & {
  filtro?: string
  annuncio?: string
  avvia?: boolean // «Avvia ricerca» dalla palette dei comandi
  scheda?: "fonti" | "concorsi" // le notifiche sulle fonti aprono Annunci › Fonti; «Concorsi» (T9)
}

export const Route = createFileRoute("/_layout/annunci")({
  component: Annunci,
  validateSearch: (search: Record<string, unknown>): AnnunciSearch => ({
    ...readFilters(search), // barra dei filtri, mansione e giorni (spec otto funzioni §2.3)
    filtro: typeof search.filtro === "string" ? search.filtro : undefined,
    annuncio: typeof search.annuncio === "string" ? search.annuncio : undefined,
    avvia: search.avvia === true || search.avvia === "true" ? true : undefined,
    scheda:
      search.scheda === "fonti" || search.scheda === "concorsi"
        ? search.scheda
        : undefined,
  }),
  head: () => ({ meta: [{ title: "Annunci - SearchJob" }] }),
})

function Annunci() {
  const { active, isLoading, isError } = useActiveProfile()
  const urlSearch = Route.useSearch()
  const { mansione, giorni, filtro, annuncio, avvia, scheda } = urlSearch
  const filters = readFilters(urlSearch)
  const navigate = useNavigate({ from: Route.fullPath }) // dalla Dashboard: annunci di una mansione nel periodo
  const appSettings = useQuery({
    queryKey: [K.appSettings],
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
  })
  const id = active?.id ?? ""
  const search = useSearchRun(id)
  const started = useRef(false)
  useEffect(() => {
    if (!avvia || !id || started.current) return
    started.current = true // una sola volta, poi il parametro sparisce dall'URL
    if (!search.running) search.start.mutate()
    navigate({ search: (s) => ({ ...s, avvia: undefined }), replace: true })
  }, [avvia, id, search.running, search.start, navigate])
  const sourcesList = useSources(id).data ?? []
  const prefs = useQuery({
    queryKey: profileKey(id, "preferences"),
    queryFn: () =>
      ProfileDataService.dataGetPreferences({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  const jobs = useQuery({
    queryKey: [K.jobs, id],
    queryFn: () =>
      JobsService.listJobs({ path: { profile_id: id } }).then((r) => r.data),
    enabled: Boolean(id),
  })
  const apps = useQuery({
    queryKey: [K.applications, id],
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
  const sourceNames = [
    ...new Set((jobs.data ?? []).map((j) => j.job.source ?? "")),
  ]
    .filter(Boolean)
    .sort()
  return (
    <JobsSearchBar
      profileId={id}
      filters={filters}
      sources={sourceNames}
      running={search.running}
      runningSavedId={search.runningSavedId}
      onStart={() => search.start.mutate(undefined)}
      onStartSaved={(savedId) => search.start.mutate(savedId)}
      onFilters={(f) =>
        navigate({
          search: (prev) => ({
            filtro: prev.filtro,
            annuncio: prev.annuncio,
            ...f,
          }),
          replace: true,
        })
      }
    >
      {(slots) => (
        <JobsView
          profileId={id}
          jobs={jobs.data}
          loading={jobs.isPending}
          error={jobs.error}
          onRetry={() => jobs.refetch()}
          applications={apps.data ?? []}
          threshold={minScoreForVote(
            appSettings.data?.score_threshold ?? DEFAULT_VOTE_THRESHOLD,
          )}
          maxMinutes={prefs.data?.max_travel_minutes}
          mansione={mansione}
          giorni={giorni}
          filter={filtro}
          selectedId={annuncio}
          onState={(s) =>
            navigate({ search: (prev) => ({ ...prev, ...s }), replace: true })
          }
          search={{
            running: search.running,
            task: search.task,
            last: search.last,
            onStart: () => search.start.mutate(undefined),
            controls: {
              onStop: () => search.taskId && search.stop.mutate(search.taskId),
              onPostpone: () =>
                search.taskId && search.postpone.mutate(search.taskId),
              onRunNow: () =>
                search.taskId && search.runNow.mutate(search.taskId),
              busy:
                search.stop.isPending ||
                search.postpone.isPending ||
                search.runNow.isPending,
            },
          }}
          sources={{
            active: sourcesList.filter((s) => s.status === "attiva").length,
            toFix: sourcesList.filter((s) => NEEDS_FIX.has(s.status ?? ""))
              .length,
          }}
          sourcesPanel={<SourcesTab profileId={id} />}
          initialTab={scheda}
          completeness={<CompletenessWarning profileId={id} purpose="search" />}
          filters={filters}
          onCompare={(ids) =>
            navigate({
              to: "/annunci/confronta",
              search: { ids: ids.join(",") },
            })
          }
          headerMenu={slots.headerMenu}
          filtersBar={slots.filterBar}
          chipsBar={slots.chips}
          newSearchDialog={slots.dialog}
          onNewSearch={slots.openNew}
          onExport={(fmt) => exportJobs(id, fmt)}
        />
      )}
    </JobsSearchBar>
  )
}
