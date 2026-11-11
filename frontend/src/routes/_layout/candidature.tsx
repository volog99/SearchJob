import { createFileRoute, useNavigate } from "@tanstack/react-router"

import ApplicationsPage from "@/components/Applications/ApplicationsPage"
import useApplications from "@/components/Applications/useApplications"
import useGoToView from "@/components/Applications/useGoToView"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import useActiveProfile from "@/hooks/useActiveProfile"

type CandidatureSearch = { app?: string; vista?: "bacheca" }

export const Route = createFileRoute("/_layout/candidature")({
  component: Candidature,
  validateSearch: (s: Record<string, unknown>): CandidatureSearch => ({
    app: typeof s.app === "string" ? s.app : undefined,
    vista: s.vista === "bacheca" ? "bacheca" : undefined,
  }),
  head: () => ({ meta: [{ title: "Candidature - SearchJob" }] }),
})

function Candidature() {
  const { active, isLoading, isError } = useActiveProfile()
  const id = active?.id ?? ""
  const apps = useApplications(id)
  // Il dettaglio aperto sta nell'URL (?app=…): «Indietro» del browser lo chiude,
  // e un clic su una notifica apre quella candidatura.
  const { app: open, vista } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const goTo = useGoToView()
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="Qui segui le candidature inviate: stato, risposte e prossimi passi."
      />
    )
  return (
    <ApplicationsPage
      profileId={id}
      view={vista === "bacheca" ? "bacheca" : "elenco"}
      onView={goTo}
      apps={apps.data}
      loading={apps.isPending}
      error={apps.error}
      onRetry={() => apps.refetch()}
      open={open}
      onOpen={(app) =>
        navigate({ search: (s) => ({ ...s, app: app ?? undefined }) })
      }
    />
  )
}
