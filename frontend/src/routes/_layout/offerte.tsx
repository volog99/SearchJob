// Confronto offerte (spec Confronto offerte §2): vista «Offerte» delle Candidature, 2–4 offerte affiancate.
import { createFileRoute, useNavigate } from "@tanstack/react-router"

import ApplicationsPage from "@/components/Applications/ApplicationsPage"
import useApplications from "@/components/Applications/useApplications"
import useGoToView from "@/components/Applications/useGoToView"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import OffersView from "@/components/Offers/OffersView"
import useActiveProfile from "@/hooks/useActiveProfile"

type OfferteSearch = { ids?: string }

export const Route = createFileRoute("/_layout/offerte")({
  component: Offerte,
  validateSearch: (search: Record<string, unknown>): OfferteSearch => ({
    ids: typeof search.ids === "string" ? search.ids : undefined,
  }),
  head: () => ({ meta: [{ title: "Confronto offerte - SearchJob" }] }),
})

function Offerte() {
  const { active, isLoading, isError } = useActiveProfile()
  const { ids } = Route.useSearch()
  const id = active?.id ?? ""
  const apps = useApplications(id)
  const navigate = useNavigate()
  const goTo = useGoToView()
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile error={isError} what="Qui confronti le offerte ricevute." />
    )
  return (
    <ApplicationsPage
      profileId={id}
      view="offerte"
      onView={goTo}
      apps={apps.data}
      loading={apps.isPending}
      error={apps.error}
      onRetry={() => apps.refetch()}
      onOpen={(app) =>
        navigate({ to: "/candidature", search: { app: app ?? undefined } })
      }
      offerte={<OffersView profileId={id} ids={ids} apps={apps.data ?? []} />}
    />
  )
}
