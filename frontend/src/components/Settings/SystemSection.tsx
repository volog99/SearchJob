// Sezione «Sistema» (grafica M4): stato della ricerca automatica e uso dell'AI, manutenzione, poi le chiavi API.
import { useQuery } from "@tanstack/react-query"

import { DashboardService, type SystemStatus as SystemData } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import useActiveProfile from "@/hooks/useActiveProfile"
import { formatDateTime } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import KeysSection from "./KeysSection"
import MaintenanceCard from "./MaintenanceCard"
import { fieldAnchor } from "./settingsFields"
import UpdateCard from "./UpdateCard"
import { useAppSettings } from "./useAppSettings"

const when = (value?: string | null) => (value ? formatDateTime(value) : "n.d.")

/** Stato del sistema: ultima e prossima ricerca, token AI del mese. */
export function SystemStatus({ system }: { system: SystemData }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Stato del sistema</CardTitle>
      </CardHeader>
      <CardContent
        className="grid gap-1 text-sm tabular-nums"
        data-testid="stato-sistema"
      >
        <span>Ultima ricerca: {when(system.last_search)}</span>
        <span>Prossima ricerca: {when(system.next_search)}</span>
        <span>
          Token AI del mese: {system.tokens_month ?? "n.d."}
          {system.cost_month_eur
            ? ` (circa ${system.cost_month_eur.toFixed(2)} €)`
            : ""}
        </span>
      </CardContent>
    </Card>
  )
}

function SystemCard() {
  const { active } = useActiveProfile()
  const id = active?.id ?? ""
  const q = useQuery({
    queryKey: [K.dashboardSystem, id],
    queryFn: () =>
      DashboardService.readDashboard({
        query: { profile_id: id, days: 0 },
      }).then((r) => r.data.system),
    enabled: Boolean(id),
    meta: { errorToast: false },
  })
  if (!id)
    return (
      <p className="text-sm text-muted-foreground">
        Lo stato della ricerca compare quando c'è un profilo.
      </p>
    )
  if (q.data) return <SystemStatus system={q.data} />
  if (q.isError)
    return (
      <p className="text-sm text-muted-foreground">
        Non riesco a leggere lo stato del sistema.
      </p>
    )
  return <Skeleton className="h-28" />
}

export default function SystemSection({
  admin,
  service,
}: {
  admin: boolean
  service?: string
}) {
  const { data, save } = useAppSettings()
  return (
    <div className="flex flex-col gap-6">
      <SystemCard />
      <UpdateCard admin={admin} />
      {admin && <MaintenanceCard data={data} save={save} />}
      {admin ? (
        <div id={fieldAnchor("chiavi_api")} className="flex flex-col gap-4">
          <h3 className="text-base font-semibold">Chiavi API</h3>
          <KeysSection service={service} />
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">
          Le chiavi API le gestisce l'amministratore.
        </p>
      )}
    </div>
  )
}
