import type { AgentErrorDevOut } from "@/client"
import { PageLoading } from "@/components/Common/PageState"
import { Card, CardContent } from "@/components/ui/card"
import { SeverityBadge } from "./severity"

/** Scheda «Sviluppo»: errori del registro di sviluppo con la regola che li evita. */
export default function DevErrors({
  data,
  failed = false,
  match,
}: {
  data?: AgentErrorDevOut
  failed?: boolean
  match: (severity: string, text: string) => boolean
}) {
  if (failed)
    return (
      <p className="text-sm text-destructive" role="alert">
        Impossibile leggere il registro di sviluppo. Riprova ricaricando la
        pagina.
      </p>
    )
  if (!data) return <PageLoading />
  if (data.missing)
    return (
      <p className="text-sm text-muted-foreground">
        Il registro degli errori di sviluppo non è disponibile in questa
        installazione.
      </p>
    )
  const items = data.items.filter((e) =>
    match(e.severity, `${e.number} ${e.phase} ${e.error} ${e.rule}`),
  )
  return (
    <div className="flex flex-col gap-3">
      {data.warnings.length > 0 && (
        <p className="text-sm text-warning" data-testid="avvisi-registro">
          {data.warnings.length === 1
            ? "1 riga del registro non è leggibile ed è stata saltata."
            : `${data.warnings.length} righe del registro non sono leggibili e sono state saltate.`}
        </p>
      )}
      {items.length === 0 && (
        <p className="text-sm text-muted-foreground">Nessun errore trovato.</p>
      )}
      {items.map((e) => (
        <Card key={e.number} data-testid="errore-sviluppo">
          <CardContent className="flex flex-col gap-1 p-4 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <SeverityBadge value={e.severity} />
              <span className="font-semibold">n. {e.number}</span>
              <span className="text-muted-foreground">{e.phase}</span>
            </div>
            <p>{e.error}</p>
            <p className="text-muted-foreground">Regola: {e.rule}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}
