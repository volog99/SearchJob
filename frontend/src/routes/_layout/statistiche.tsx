// Statistiche (spec ridisegno §3.4): ciò che funziona nelle candidature e i voti degli annunci. Prima era la
// vista «Risultati» delle Candidature (`/risultati`, che ora rinvia qui).
import { useQuery } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"

import { AppSettingsService } from "@/client"
import PageHeader from "@/components/Common/PageHeader"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import AndamentoView from "@/components/Insights/AndamentoView"
import InsightsView from "@/components/Insights/InsightsView"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useActiveProfile from "@/hooks/useActiveProfile"
import { useBreadcrumbs } from "@/lib/breadcrumbs"
import { K } from "@/lib/queryKeys"
import { DEFAULT_VOTE_THRESHOLD } from "@/lib/vote"

export const Route = createFileRoute("/_layout/statistiche")({
  component: Statistiche,
  head: () => ({ meta: [{ title: "Statistiche - SearchJob" }] }),
})

function Statistiche() {
  const { active, isLoading, isError } = useActiveProfile()
  useBreadcrumbs([{ label: "Statistiche" }])
  const settings = useQuery({
    queryKey: [K.appSettings],
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
  })
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="Le statistiche mostrano i voti degli annunci e cosa funziona nelle tue candidature."
      />
    )
  return (
    <div className="flex flex-col text-sm">
      <PageHeader
        title="Statistiche"
        subtitle="Calcolate sul tuo computer, senza AI."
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
      <Tabs defaultValue="risultati" className="gap-4">
        <TabsList>
          <TabsTrigger value="risultati">Risultati</TabsTrigger>
          <TabsTrigger value="andamento">Andamento</TabsTrigger>
        </TabsList>
        <TabsContent value="risultati">
          <InsightsView
            profileId={active.id ?? ""}
            intro={false}
            thresholdVote={
              settings.data?.score_threshold ?? DEFAULT_VOTE_THRESHOLD
            }
          />
        </TabsContent>
        <TabsContent value="andamento">
          <AndamentoView profileId={active.id ?? ""} />
        </TabsContent>
      </Tabs>
    </div>
  )
}
