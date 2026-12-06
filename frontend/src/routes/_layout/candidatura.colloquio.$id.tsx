// Pagina del colloquio di una candidatura (R8b): preparazione prima, esito dopo.
import { createFileRoute, Link } from "@tanstack/react-router"

import AppMissing from "@/components/Applications/AppMissing"
import InterviewPage from "@/components/Applications/InterviewPage"
import useApplications from "@/components/Applications/useApplications"
import {
  NoProfile,
  PageError,
  PageLoading,
} from "@/components/Common/PageState"
import useActiveProfile from "@/hooks/useActiveProfile"

export const Route = createFileRoute("/_layout/candidatura/colloquio/$id")({
  component: Colloquio,
  head: () => ({ meta: [{ title: "Colloquio - SearchJob" }] }),
})

function Colloquio() {
  const { id } = Route.useParams()
  const { active, isLoading, isError } = useActiveProfile()
  const apps = useApplications(active?.id ?? "")
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="Qui prepari un colloquio e segni com'è andato."
      />
    )
  if (apps.error)
    return (
      <PageError
        what="il colloquio"
        error={apps.error}
        onRetry={() => apps.refetch()}
      />
    )
  if (apps.isPending) return <PageLoading />
  const app = apps.data.find((a) => a.id === id)
  if (!app) return <AppMissing what="Il colloquio" />
  return (
    <div className="flex flex-col gap-2">
      <Link
        to="/candidature"
        search={{ app: app.id }}
        className="text-foreground-secondary hover:text-foreground w-fit text-sm underline underline-offset-4"
      >
        ← Candidature
      </Link>
      <InterviewPage app={app} profileId={active.id ?? ""} />
    </div>
  )
}
