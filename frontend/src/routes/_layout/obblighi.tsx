// Obblighi NASpI e ADI (spec Obblighi del disoccupato §3): sostegni, calendario, convocazioni e registro.
// Dati sensibili: restano su questo computer e non vanno mai all'AI.
import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { ObligationsService } from "@/client"
import PageHeader from "@/components/Common/PageHeader"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import QueryState from "@/components/Common/QueryState"
import ActivityJournal from "@/components/Obligations/ActivityJournal"
import NextDue from "@/components/Obligations/NextDue"
import ObligationsCalendar from "@/components/Obligations/ObligationsCalendar"
import PublicServicesCard from "@/components/Obligations/PublicServicesCard"
import SflCard from "@/components/Obligations/SflCard"
import SummonsForm from "@/components/Obligations/SummonsForm"
import SummonsList from "@/components/Obligations/SummonsList"
import SupportsCard from "@/components/Obligations/SupportsCard"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useActiveProfile from "@/hooks/useActiveProfile"
import { K } from "@/lib/queryKeys"

export const Route = createFileRoute("/_layout/obblighi")({
  component: Obblighi,
  head: () => ({ meta: [{ title: "Obblighi - SearchJob" }] }),
})

function Obblighi() {
  const { active, isLoading, isError } = useActiveProfile()
  const id = active?.id ?? ""
  const supports = useQuery({
    queryKey: [K.supports, id],
    queryFn: () =>
      ObligationsService.getSupports({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  const due = useQuery({
    queryKey: [K.obligations, id],
    queryFn: () =>
      ObligationsService.getObligations({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  if (isLoading || supports.isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="Qui tieni il calendario degli obblighi NASpI e ADI."
      />
    )
  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        className="mb-0"
        title="Obblighi"
        subtitle="Scadenze di NASpI e ADI con promemoria. Restano solo su questo computer e non vanno mai all'AI."
      />
      <SflCard profileId={id} />
      {/* montato a dati letti e solo al cambio di profilo: col salvataggio automatico una chiave legata ai dati
          lo rimonterebbe a ogni salvataggio, perdendo l'indicatore e ciò che si sta scrivendo (G30) */}
      {supports.data && (
        <SupportsCard key={id} profileId={id} value={supports.data} />
      )}
      <Card>
        <CardHeader>
          <CardTitle>Calendario</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <QueryState
            what="gli obblighi"
            loading={due.isLoading}
            error={due.error}
            onRetry={() => due.refetch()}
          >
            <NextDue rows={due.data ?? []} />
            <ObligationsCalendar profileId={id} rows={due.data ?? []} />
          </QueryState>
          <h3 className="font-medium">Convocazioni</h3>
          <SummonsList profileId={id} />
          <SummonsForm profileId={id} />
        </CardContent>
      </Card>
      <ActivityJournal profileId={id} />
      <PublicServicesCard profileId={id} />
    </div>
  )
}
