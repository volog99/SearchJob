// Pagina di un'offerta ricevuta (R8b): confronto, mercato, cosa chiedere, risposta.
import { createFileRoute, Link } from "@tanstack/react-router"

import AppMissing from "@/components/Applications/AppMissing"
import useApplications from "@/components/Applications/useApplications"
import {
  NoProfile,
  PageError,
  PageLoading,
} from "@/components/Common/PageState"
import OfferPage from "@/components/Offers/OfferPage"
import useActiveProfile from "@/hooks/useActiveProfile"

export const Route = createFileRoute("/_layout/candidatura/offerta/$id")({
  component: Offerta,
  head: () => ({ meta: [{ title: "Offerta - SearchJob" }] }),
})

function Offerta() {
  const { id } = Route.useParams()
  const { active, isLoading, isError } = useActiveProfile()
  const apps = useApplications(active?.id ?? "")
  if (isLoading) return <PageLoading />
  if (!active)
    return <NoProfile error={isError} what="Qui valuti un'offerta ricevuta." />
  if (apps.error)
    return (
      <PageError
        what="l'offerta"
        error={apps.error}
        onRetry={() => apps.refetch()}
      />
    )
  if (apps.isPending) return <PageLoading />
  const app = apps.data.find((a) => a.id === id)
  if (!app) return <AppMissing what="L'offerta" />
  return (
    <div className="flex flex-col gap-2">
      <Link
        to="/candidature"
        search={{ app: app.id }}
        className="text-foreground-secondary hover:text-foreground w-fit text-sm underline underline-offset-4"
      >
        ← Candidature
      </Link>
      <OfferPage
        app={app}
        others={apps.data.filter((a) => a.status === "offerta" && a.id !== id)}
        profileId={active.id ?? ""}
      />
    </div>
  )
}
