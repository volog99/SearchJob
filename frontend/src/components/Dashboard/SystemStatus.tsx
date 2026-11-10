import type { SystemStatus as SystemData } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { formatDateTime } from "@/lib/dates"

const when = (value?: string | null) => (value ? formatDateTime(value) : "n.d.")

/** Stato del sistema: ultima e prossima ricerca, token AI del mese. */
export default function SystemStatus({ system }: { system: SystemData }) {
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
