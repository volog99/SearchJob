import { Link } from "@tanstack/react-router"

import type { DashboardKeySummary } from "@/client"
import { abbrev, exactNumber } from "@/components/Settings/keysFormat"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { dashboardBalance } from "./apiKeysFormat"

function SettingsLink({ children }: { children: string }) {
  return (
    <Link
      to="/settings/$section"
      params={{ section: "chiavi" }}
      className="text-sm text-primary underline touch:py-2.5"
    >
      {children}
    </Link>
  )
}

function Tokens({ label, value }: { label: string; value: number }) {
  return (
    <span title={`${exactNumber(value)} token`}>
      {label} {abbrev(value)}
    </span>
  )
}

function KeyLine({ k }: { k: DashboardKeySummary }) {
  const balance = dashboardBalance(k.balance)
  return (
    <div className="flex min-w-0 flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5">
      <div className="min-w-0">
        <span className="font-medium">{k.label}</span>{" "}
        <span className="text-muted-foreground">{k.service_name}</span>
      </div>
      <div className="flex flex-wrap items-baseline gap-x-3 text-muted-foreground">
        <span
          className={balance.warn ? "text-warning" : "text-foreground"}
          data-testid="saldo-chiave"
        >
          {balance.text}
          {balance.estimated && (
            <span className="text-muted-foreground"> stimato</span>
          )}
        </span>
        <Tokens label="Input" value={k.input_tokens ?? 0} />
        <Tokens label="Output" value={k.output_tokens ?? 0} />
      </div>
    </div>
  )
}

/** Riquadro «Chiavi API»: saldo e token del mese di ogni chiave salvata (spec Verifica chiavi §7.1). */
export default function ApiKeys({
  keys,
  loading,
  error,
}: {
  keys?: DashboardKeySummary[] | null
  loading: boolean
  error: boolean
}) {
  return (
    <Card data-testid="dashboard-chiavi">
      <CardHeader className="flex flex-row items-center justify-between gap-2">
        <CardTitle>Chiavi API</CardTitle>
        <SettingsLink>Gestisci chiavi</SettingsLink>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        {loading && <Skeleton className="h-12 w-full" />}
        {!loading && error && (
          <p className="text-destructive">
            Non riesco a caricare le chiavi API. Riprova tra poco.
          </p>
        )}
        {!loading && !error && !keys?.length && (
          <p className="text-muted-foreground">
            Nessuna chiave API:{" "}
            <SettingsLink>aggiungine una nelle Impostazioni</SettingsLink>
          </p>
        )}
        {!loading && !error && (keys?.length ?? 0) > 0 && (
          <p className="text-xs text-muted-foreground">
            Token di questo mese, solo l'uso da SearchJob.
          </p>
        )}
        {!loading && !error && keys?.map((k) => <KeyLine key={k.id} k={k} />)}
      </CardContent>
    </Card>
  )
}
