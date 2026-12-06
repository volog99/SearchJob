import { createFileRoute, useNavigate } from "@tanstack/react-router"

import ApplicationsPage from "@/components/Applications/ApplicationsPage"
import useApplications from "@/components/Applications/useApplications"
import { type Filter, isFilter } from "@/components/Applications/views"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import useActiveProfile from "@/hooks/useActiveProfile"

type CandidatureSearch = { app?: string; vista?: "bacheca"; filtro?: Filter }

export const Route = createFileRoute("/_layout/candidature")({
  component: Candidature,
  validateSearch: (s: Record<string, unknown>): CandidatureSearch => ({
    app: typeof s.app === "string" ? s.app : undefined,
    vista: s.vista === "bacheca" ? "bacheca" : undefined,
    filtro: isFilter(s.filtro) && s.filtro !== "tutte" ? s.filtro : undefined,
  }),
  head: () => ({ meta: [{ title: "Candidature - SearchJob" }] }),
})

function Candidature() {
  const { active, isLoading, isError } = useActiveProfile()
  const id = active?.id ?? ""
  const apps = useApplications(id)
  // La candidatura scelta, la linguetta e la vista stanno nell'URL (?app=…&filtro=…): «Indietro» del browser torna
  // alla scelta di prima, e un clic su una notifica apre quella candidatura.
  const { app: open, vista, filtro } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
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
      onView={(view) =>
        navigate({
          search: (s) => ({
            ...s,
            vista: view === "bacheca" ? "bacheca" : undefined,
          }),
        })
      }
      filter={filtro ?? "tutte"}
      onFilter={(f) =>
        navigate({
          search: (s) => ({ ...s, filtro: f === "tutte" ? undefined : f }),
          replace: true,
        })
      }
      apps={apps.data}
      loading={apps.isPending}
      error={apps.error}
      onRetry={() => apps.refetch()}
      open={open}
      onOpen={(app) =>
        navigate({
          search: (s) => ({ ...s, app: app ?? undefined }),
          replace: Boolean(app) && Boolean(open), // cambiare riga non riempie la cronologia del browser
        })
      }
    />
  )
}
