// Vista «Offerte» delle Candidature (grafica 2026-11-10 §6): le offerte come schede di confronto, due per riga,
// con il valore migliore di ogni voce evidenziato (`data-best`). Nessun voto complessivo: decide l'utente.
import { useQuery } from "@tanstack/react-query"
import { Pencil } from "lucide-react"
import { useState } from "react"

import { type ApplicationOut, type OfferColumn, OffersService } from "@/client"
import EmptyState from "@/components/Common/EmptyState"
import { PageError, PageLoading } from "@/components/Common/PageState"
import { CommuteAttribution } from "@/components/Jobs/CommuteLine"
import { Button } from "@/components/ui/button"
import { K } from "@/lib/queryKeys"
import { cn } from "@/lib/utils"
import Negotiate from "./Negotiate"
import OfferEditor from "./OfferEditor"
import { ROWS } from "./offerRows"

const ORIGIN: Record<string, string> = {
  annuncio: "dall'annuncio",
  manuale: "inserito da te",
}

export default function OffersView({
  profileId,
  ids,
  apps,
}: {
  profileId: string
  ids?: string
  apps: ApplicationOut[]
}) {
  // dalla scheda «Offerte» senza scelta: le candidature in stato «offerta» (al massimo 4)
  const list = ids
    ? ids.split(",").filter(Boolean)
    : apps
        .filter((a) => a.status === "offerta")
        .slice(0, 4)
        .map((a) => a.id ?? "")
  const [editing, setEditing] = useState<string | null>(null)
  const [replyTo, setReplyTo] = useState<OfferColumn | null>(null)
  const cmp = useQuery({
    queryKey: [K.offers, profileId, list.join(",")],
    queryFn: async () => {
      const request = {
        path: { profile_id: profileId },
        query: { ids: list },
      }
      const saved = (await OffersService.compareOffers(request)).data
      // la lettura non calcola nulla: se un tragitto manca, si chiede il calcolo
      return saved?.columns.some((c) => c.commute?.pending)
        ? (await OffersService.computeOfferCommutes(request)).data
        : saved
    },
    enabled: Boolean(profileId) && list.length > 0,
  })
  const cols = cmp.data?.columns ?? []
  // un tempo dai mezzi di Transitous chiede il link visibile alle sue fonti
  const linked = cols.find((c) => c.commute?.attribution_url)?.commute
  const best = (cmp.data?.best ?? {}) as Record<string, string>
  return (
    <div className="flex flex-col gap-4" data-testid="vista-offerte">
      <div>
        <h2 className="text-[17px] font-semibold leading-6">
          Confronto offerte
        </h2>
        <p className="text-[13px] text-muted-foreground">
          In evidenza il valore migliore di ogni voce. Nessun voto complessivo:
          decidi tu.
        </p>
      </div>
      {list.length === 0 && (
        <EmptyState
          title="Nessuna offerta da confrontare."
          description="Quando una candidatura passa allo stato «offerta» compare qui."
        />
      )}
      {list.length > 0 && cmp.isPending && <PageLoading />}
      {cmp.isError && (
        <PageError
          what="le offerte"
          title="Offerte non trovate: forse non sono più in stato «offerta»."
          error={cmp.error}
          onRetry={() => cmp.refetch()}
        />
      )}
      {cols.length > 0 && (
        <div className="grid gap-4 md:grid-cols-2">
          {cols.map((c) => (
            <article
              key={c.application_id}
              data-testid="scheda-offerta"
              className={cn(
                "flex flex-col gap-3 rounded-[10px] border bg-card p-4",
                c.expired && "opacity-60",
              )}
            >
              <header className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <h3 className="text-[15px] font-semibold leading-5">
                    {c.company ?? "Azienda"}
                  </h3>
                  <p className="text-[13px] text-muted-foreground">{c.title}</p>
                </div>
                <div className="flex shrink-0 gap-1">
                  <Button
                    size="icon-sm"
                    variant="ghost"
                    aria-label={`Modifica ${c.company ?? "offerta"}`}
                    onClick={() =>
                      setEditing(
                        editing === c.application_id ? null : c.application_id,
                      )
                    }
                  >
                    <Pencil className="size-4" aria-hidden />
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setReplyTo(c)}
                  >
                    Prepara risposta
                  </Button>
                </div>
              </header>
              {editing === c.application_id && (
                <OfferEditor
                  appId={c.application_id}
                  details={c.details}
                  onClose={() => setEditing(null)}
                />
              )}
              <dl className="divide-y divide-row-divider text-sm">
                {ROWS.map((r) => {
                  const top = best[r.key] === c.application_id
                  const origin = r.origin
                    ? ORIGIN[
                        (c.details.origine as Record<string, string>)?.[
                          r.origin
                        ] ?? ""
                      ]
                    : undefined
                  return (
                    <div
                      key={r.key}
                      className="flex items-baseline justify-between gap-3 py-1.5"
                    >
                      <dt className="text-muted-foreground">{r.label}</dt>
                      <dd
                        data-best={top || undefined}
                        className={cn(
                          "text-right font-mono tabular-nums",
                          top &&
                            "rounded-[4px] bg-success-soft px-1.5 font-semibold text-success",
                        )}
                      >
                        {r.value(c)}
                        {origin && (
                          <span className="block font-sans text-xs font-normal text-muted-foreground">
                            {origin}
                          </span>
                        )}
                      </dd>
                    </div>
                  )
                })}
              </dl>
            </article>
          ))}
          <p className="text-xs text-muted-foreground md:col-span-2">
            Tempi su strada © OpenStreetMap contributors.
          </p>
          {linked && (
            <p className="md:col-span-2">
              <CommuteAttribution commute={linked} />
            </p>
          )}
        </div>
      )}
      {replyTo && (
        <Negotiate
          key={replyTo.application_id}
          appId={replyTo.application_id}
          company={replyTo.company}
          initialText={replyTo.details.bozza as string | null | undefined}
          onClose={() => setReplyTo(null)}
        />
      )}
    </div>
  )
}
