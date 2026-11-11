import { createFileRoute, useNavigate } from "@tanstack/react-router"

import ApplicationsPage from "@/components/Applications/ApplicationsPage"
import useApplications from "@/components/Applications/useApplications"
import useGoToView from "@/components/Applications/useGoToView"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import InsightsView from "@/components/Insights/InsightsView"
import useActiveProfile from "@/hooks/useActiveProfile"

export const Route = createFileRoute("/_layout/risultati")({
  component: Risultati,
  head: () => ({ meta: [{ title: "Risultati - SearchJob" }] }),
})

function Risultati() {
  const { active, isLoading, isError } = useActiveProfile()
  const id = active?.id ?? ""
  const apps = useApplications(id)
  const navigate = useNavigate()
  const goTo = useGoToView()
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="I risultati mostrano cosa funziona nelle tue candidature: fonti, canali e tassi di risposta."
      />
    )
  return (
    <ApplicationsPage
      profileId={id}
      view="risultati"
      onView={goTo}
      apps={apps.data}
      loading={apps.isPending}
      error={apps.error}
      onRetry={() => apps.refetch()}
      onOpen={(app) =>
        navigate({ to: "/candidature", search: { app: app ?? undefined } })
      }
      risultati={<InsightsView profileId={id} />}
    />
  )
}
