// Annunci → Confronto (spec otto funzioni §2.4): 2-3 annunci scelti con la casella «Confronta».
import { useQuery } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"

import { JobsService } from "@/client"
import EmptyState from "@/components/Common/EmptyState"
import PageHeader from "@/components/Common/PageHeader"
import {
  NoProfile,
  PageError,
  PageLoading,
} from "@/components/Common/PageState"
import CompareView from "@/components/Jobs/CompareView"
import useActiveProfile from "@/hooks/useActiveProfile"
import { useBreadcrumbs } from "@/lib/breadcrumbs"
import { K } from "@/lib/queryKeys"

export const Route = createFileRoute("/_layout/annunci_/confronta")({
  component: Confronta,
  validateSearch: (search: Record<string, unknown>): { ids?: string } => ({
    ids: typeof search.ids === "string" ? search.ids : undefined,
  }),
  head: () => ({ meta: [{ title: "Confronto annunci - SearchJob" }] }),
})

function Confronta() {
  const { active, isLoading, isError } = useActiveProfile()
  const { ids } = Route.useSearch()
  const wanted = (ids ?? "").split(",").filter(Boolean).slice(0, 3)
  const id = active?.id ?? ""
  useBreadcrumbs([{ label: "Annunci", to: "/annunci" }, { label: "Confronto" }])
  const jobs = useQuery({
    queryKey: [K.jobs, id], // stessa chiave degli Annunci: di solito già in memoria
    queryFn: () =>
      JobsService.listJobs({ path: { profile_id: id } }).then((r) => r.data),
    enabled: Boolean(id),
  })
  if (isLoading || jobs.isPending) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="Il confronto usa gli annunci del profilo."
      />
    )
  if (jobs.isError)
    return (
      <PageError
        what="gli annunci"
        error={jobs.error}
        onRetry={() => jobs.refetch()}
      />
    )
  const chosen = wanted
    .map((w) => (jobs.data ?? []).find((j) => j.job.id === w))
    .filter((j) => j !== undefined)
  return (
    <div className="flex flex-col gap-4 text-sm">
      <PageHeader
        title="Confronto annunci"
        subtitle={
          <Link to="/annunci" className="underline underline-offset-2">
            Torna agli annunci
          </Link>
        }
      />
      {chosen.length < 2 ? (
        <EmptyState
          title="Servono almeno 2 annunci."
          description="Negli Annunci spunta «Confronta» su 2 o 3 righe, poi premi «Confronta»."
        />
      ) : (
        <CompareView profileId={id} jobs={chosen} />
      )}
    </div>
  )
}
