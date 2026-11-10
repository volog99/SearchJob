// Confronto offerte (spec Confronto offerte §2): 2–4 offerte affiancate, il migliore di ogni riga evidenziato.
import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { Pencil } from "lucide-react"
import { useState } from "react"

import { ApplicationsService, type OfferColumn, OffersService } from "@/client"
import ApplicationsTabs from "@/components/Applications/ApplicationsTabs"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import Negotiate from "@/components/Offers/Negotiate"
import OfferEditor from "@/components/Offers/OfferEditor"
import { ROWS } from "@/components/Offers/offerRows"
import { Button } from "@/components/ui/button"
import useActiveProfile from "@/hooks/useActiveProfile"

type OfferteSearch = { ids?: string }

export const Route = createFileRoute("/_layout/offerte")({
  component: Offerte,
  validateSearch: (search: Record<string, unknown>): OfferteSearch => ({
    ids: typeof search.ids === "string" ? search.ids : undefined,
  }),
  head: () => ({ meta: [{ title: "Confronto offerte - SearchJob" }] }),
})

const ORIGIN: Record<string, string> = {
  annuncio: "dall'annuncio",
  manuale: "inserito da te",
}

function Offerte() {
  const { active, isLoading, isError } = useActiveProfile()
  const { ids } = Route.useSearch()
  const id = active?.id ?? ""
  // dalla scheda «Offerte» senza scelta: le candidature in stato «offerta» (al massimo 4)
  const apps = useQuery({
    queryKey: ["applications", id],
    queryFn: () =>
      ApplicationsService.listApplications({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id) && !ids,
  })
  const list = ids
    ? ids.split(",").filter(Boolean)
    : (apps.data ?? [])
        .filter((a) => a.status === "offerta")
        .slice(0, 4)
        .map((a) => a.id ?? "")
  const [editing, setEditing] = useState<string | null>(null)
  const [replyTo, setReplyTo] = useState<OfferColumn | null>(null)
  const cmp = useQuery({
    queryKey: ["offers", id, list.join(",")],
    queryFn: () =>
      OffersService.compareOffers({
        path: { profile_id: id },
        query: { ids: list },
      }).then((r) => r.data),
    enabled: Boolean(id) && list.length > 0,
  })
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile error={isError} what="Qui confronti le offerte ricevute." />
    )
  const cols = cmp.data?.columns ?? []
  const best = (cmp.data?.best ?? {}) as Record<string, string>
  return (
    <div className="flex flex-col gap-5">
      <ApplicationsTabs />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Confronto offerte</h1>
          <p className="text-muted-foreground">
            In evidenza il valore migliore di ogni riga. Nessun voto
            complessivo: decidi tu.
          </p>
        </div>
      </div>
      {list.length === 0 && (
        <p className="text-sm text-muted-foreground">
          Nessuna offerta da confrontare: quando una candidatura passa allo
          stato «offerta» compare qui.
        </p>
      )}
      {cmp.isError && (
        <p className="text-sm text-destructive">
          Offerte non trovate: forse non sono più in stato «offerta».
        </p>
      )}
      {cols.length > 0 && (
        <div className="overflow-x-auto rounded-lg border">
          <table className="w-full min-w-[720px] text-sm">
            <thead>
              <tr className="border-b text-left text-xs text-muted-foreground">
                <th className="p-3">Voce</th>
                {cols.map((c) => (
                  <th
                    key={c.application_id}
                    className={`p-3 ${c.expired ? "text-muted-foreground" : "text-foreground"}`}
                  >
                    <div className="font-semibold">
                      {c.company ?? "Azienda"}
                    </div>
                    <div className="font-normal">{c.title}</div>
                    <div className="mt-1 flex gap-1">
                      <Button
                        size="sm"
                        variant="ghost"
                        aria-label={`Modifica ${c.company ?? "offerta"}`}
                        onClick={() =>
                          setEditing(
                            editing === c.application_id
                              ? null
                              : c.application_id,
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
                    {editing === c.application_id && (
                      <OfferEditor
                        appId={c.application_id}
                        details={c.details}
                        onClose={() => setEditing(null)}
                      />
                    )}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {ROWS.map((r) => (
                <tr key={r.key} className="border-b">
                  <th scope="row" className="p-3 text-left font-medium">
                    {r.label}
                  </th>
                  {cols.map((c) => {
                    const top = best[r.key] === c.application_id
                    const origin = r.origin
                      ? ORIGIN[
                          (c.details.origine as Record<string, string>)?.[
                            r.origin
                          ] ?? ""
                        ]
                      : undefined
                    return (
                      <td
                        key={c.application_id}
                        data-best={top || undefined}
                        className={`p-3 ${top ? "bg-success-soft font-semibold" : ""} ${c.expired ? "bg-muted text-muted-foreground" : ""}`}
                      >
                        {r.value(c)}
                        {origin && (
                          <span className="block text-xs font-normal text-muted-foreground">
                            {origin}
                          </span>
                        )}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="p-3 text-xs text-muted-foreground">
            Tempi su strada © OpenStreetMap contributors.
          </p>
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
