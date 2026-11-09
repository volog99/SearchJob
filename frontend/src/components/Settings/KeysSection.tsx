import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { useState } from "react"

import { type KeyOut, KeysService } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import AddKeyForm from "./AddKeyForm"
import KeyRow, { KEYS_QUERY } from "./KeyRow"

const GROUPS = [
  "Provider AI",
  "Annunci e ricerca web",
  "Aziende e reputazione",
] as const

/** Le chiavi sono dell'amministratore: enabled=false = nessuna chiamata a /keys. */
export function useKeys(enabled = true) {
  return useQuery({
    queryKey: KEYS_QUERY,
    queryFn: () => KeysService.listKeys().then((r) => r.data),
    enabled,
  })
}

const kindOf = (only?: "ai" | "servizio") => (k: KeyOut) =>
  !only || k.kind === only

/** Chiavi API (§6): una lista per gruppo, ogni riga con saldo e token del mese. */
export default function KeysSection({
  only,
  service,
}: {
  only?: "ai" | "servizio"
  service?: string
}) {
  const { data, isLoading } = useKeys()
  const [adding, setAdding] = useState(Boolean(service))
  const keys = (data ?? []).filter(kindOf(only))
  return (
    <div className="flex flex-col gap-4">
      <p className="text-xs text-muted-foreground">
        Conta solo l'uso da SearchJob. Il saldo vero è nella console del
        servizio.
      </p>
      {isLoading && <Skeleton className="h-16 w-full" />}
      {GROUPS.map((group) => {
        const rows = keys.filter((k) => k.group === group)
        if (!rows.length) return null
        return (
          <Card key={group} data-group={group}>
            <CardHeader>
              <CardTitle className="text-base">{group}</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-2">
              {rows.map((k) => (
                <KeyRow
                  key={k.id}
                  k={k}
                  canMoveFirst={
                    k.kind === "servizio" &&
                    rows.filter((r) => r.service === k.service)[0]?.id !== k.id
                  }
                />
              ))}
            </CardContent>
          </Card>
        )
      })}
      {!isLoading && !keys.length && (
        <p className="text-sm text-muted-foreground">
          Nessuna chiave ancora. Le chiavi sono facoltative: senza, l'app usa
          solo i servizi gratuiti e i modelli sul tuo PC.
        </p>
      )}
      {adding ? (
        <AddKeyForm
          initialService={service}
          only={only}
          onDone={() => setAdding(false)}
        />
      ) : (
        <div>
          <Button variant="outline" onClick={() => setAdding(true)}>
            Aggiungi chiave
          </Button>
        </div>
      )}
    </div>
  )
}

/** Riassunto nelle sezioni AI e Ricerca: quante chiavi e quante da sistemare, con il link alla gestione. */
export function KeysSummary({
  only,
  admin,
}: {
  only: "ai" | "servizio"
  admin: boolean
}) {
  const { data } = useKeys(admin)
  if (!admin)
    return (
      <p className="text-sm text-muted-foreground">
        Le chiavi API le gestisce l'amministratore.
      </p>
    )
  const keys = (data ?? []).filter(kindOf(only))
  const broken = keys.filter((k) => k.ok === false).length
  return (
    <div className="flex flex-wrap items-center gap-3 text-sm">
      <span>
        {keys.length === 0
          ? "Nessuna chiave collegata."
          : `${keys.length} ${keys.length === 1 ? "chiave collegata" : "chiavi collegate"}`}
        {broken > 0 && (
          <span className="text-destructive"> · {broken} da sistemare</span>
        )}
      </span>
      <Link
        to="/settings/$section"
        params={{ section: "chiavi" }}
        className="underline"
      >
        Gestisci chiavi
      </Link>
    </div>
  )
}
