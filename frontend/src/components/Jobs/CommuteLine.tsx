// Tragitto reale nella scheda annuncio (spec Tragitto reale §3): tempo, km, costo al mese e netto reale.
// Il tempo già calcolato arriva con l'elenco; il dettaglio (e il calcolo, se manca) solo al clic.
import { useQuery } from "@tanstack/react-query"
import { Route as RouteIcon } from "lucide-react"
import { useState } from "react"

import { type CommuteOut, JobsService } from "@/client"
import { Button } from "@/components/ui/button"
import { K } from "@/lib/queryKeys"
import { TransitSources } from "./TransitSources"

const MODE: Record<string, string> = {
  auto: "in auto",
  mezzi: "con i mezzi",
  bici: "in bici",
  piedi: "a piedi",
}
const euro = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 0 })

/** «25 min in auto · 18 km · circa 95 €/mese · netto reale 1.405 €» (con «stima» se serve). */
export function commuteText(c: CommuteOut): string {
  if (c.remote) return "Lavoro da remoto: nessun tragitto"
  if (c.minutes == null) return c.reason ?? "Tempo non calcolato"
  const parts = [`${c.minutes} min ${MODE[c.mode ?? "auto"] ?? ""}`.trim()]
  if (c.km != null) parts.push(`${euro.format(c.km)} km`)
  parts.push(
    c.monthly_cost == null
      ? "costo: indica consumo o abbonamento nelle Preferenze"
      : `circa ${euro.format(c.monthly_cost)} €/mese`,
  )
  if (c.real_net != null) parts.push(`netto reale ${euro.format(c.real_net)} €`)
  return parts.join(" · ") + (c.estimate ? " (stima)" : "")
}

/** Fonte del tempo; con `attribution_url` (Transitous) è un link visibile, come chiedono le sue regole d'uso. */
export function CommuteAttribution({ commute }: { commute: CommuteOut }) {
  const text = commute.attribution
  if (!commute.attribution_url)
    return <span className="text-xs text-muted-foreground">{text}</span>
  return (
    <a
      className="text-xs text-muted-foreground underline underline-offset-2"
      href={commute.attribution_url}
      target="_blank"
      rel="noopener noreferrer"
    >
      {text}
    </a>
  )
}

export default function CommuteLine({
  profileId,
  jobId,
  minutes,
}: {
  profileId: string
  jobId: string
  minutes?: number | null
}) {
  const [asked, setAsked] = useState(false)
  const detail = useQuery({
    queryKey: [K.commute, profileId, jobId],
    queryFn: async () => {
      const path = { profile_id: profileId, job_id: jobId }
      const saved = (await JobsService.jobCommute({ path })).data
      // la lettura non calcola nulla: se il percorso manca, si chiede il calcolo
      return saved?.pending
        ? (await JobsService.computeCommute({ path })).data
        : saved
    },
    enabled: asked,
    staleTime: 3_600_000,
  })
  if (detail.data)
    return (
      <div className="flex flex-col text-sm" data-testid="tragitto">
        <span>{commuteText(detail.data)}</span>
        <CommuteAttribution commute={detail.data} />
      </div>
    )
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
      <span>
        {minutes != null
          ? `≈ ${minutes} min di viaggio`
          : "Tempo non calcolato"}
      </span>
      {minutes != null && <TransitSources profileId={profileId} />}
      <Button
        size="sm"
        variant="ghost"
        onClick={() => setAsked(true)}
        disabled={detail.isFetching}
      >
        <RouteIcon className="size-4" aria-hidden />
        {detail.isFetching ? "Calcolo…" : "Tragitto e netto reale"}
      </Button>
      {detail.isError && (
        <span className="text-destructive">Non disponibile</span>
      )}
    </div>
  )
}
