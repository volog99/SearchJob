// Confronto offerte (spec Confronto offerte §2): 2–4 offerte affiancate, aperte da «Confronta con…» nella pagina di
// un'offerta. Senza una scelta (`?ids=`) la pagina non ha niente da mostrare e rinvia all'elenco delle Candidature.
import { createFileRoute, Link, redirect } from "@tanstack/react-router"
import useApplications from "@/components/Applications/useApplications"
import PageHeader from "@/components/Common/PageHeader"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import OffersView from "@/components/Offers/OffersView"
import useActiveProfile from "@/hooks/useActiveProfile"

type OfferteSearch = { ids?: string }

export const Route = createFileRoute("/_layout/offerte")({
  component: Offerte,
  validateSearch: (search: Record<string, unknown>): OfferteSearch => ({
    ids: typeof search.ids === "string" ? search.ids : undefined,
  }),
  beforeLoad: ({ search }) => {
    if (!search.ids) throw redirect({ to: "/candidature", replace: true })
  },
  head: () => ({ meta: [{ title: "Confronto offerte - SearchJob" }] }),
})

function Offerte() {
  const { active, isLoading, isError } = useActiveProfile()
  const { ids } = Route.useSearch()
  const id = active?.id ?? ""
  const apps = useApplications(id)
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile error={isError} what="Qui confronti le offerte ricevute." />
    )
  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        className="mb-0"
        title="Confronto offerte"
        subtitle="Le offerte affiancate, voce per voce. Nessun voto complessivo: decidi tu."
        actions={
          <Link
            to="/candidature"
            search={{}}
            className="text-foreground-secondary hover:text-foreground text-sm underline underline-offset-4"
          >
            Torna alle Candidature
          </Link>
        }
      />
      <OffersView profileId={id} ids={ids} apps={apps.data ?? []} />
    </div>
  )
}
