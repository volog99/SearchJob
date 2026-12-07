import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { CompaniesService } from "@/client"
import EmptyState from "@/components/Common/EmptyState"
import QueryState from "@/components/Common/QueryState"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import { matchesOutreach, outcomeText } from "./companyText"

const STATUS: Record<string, string> = {
  draft: "Da approvare",
  queued: "In coda",
  sending: "In invio",
  requeued: "In pausa fino a domani",
  sent: "Inviata",
  skipped: "Saltata",
  intervento: "Serve intervento",
  manual: "Da contattare a mano",
  closed: "Chiusa",
}

/** Scheda «Da inviare»: bozze da approvare (modalità B) e stato della coda. */
export default function ToSendTab({
  profileId,
  filter = "",
}: {
  profileId: string
  filter?: string
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [chosen, setChosen] = useState<Set<string>>(new Set())
  const outreach = useQuery({
    queryKey: [K.outreach, profileId],
    queryFn: () =>
      CompaniesService.listOutreach({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const companies = useQuery({
    queryKey: [K.companies, profileId],
    queryFn: () =>
      CompaniesService.listCompanies({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const byId = new Map((companies.data ?? []).map((c) => [c.company.id, c]))
  const names = new Map(
    (companies.data ?? []).map((c) => [
      c.company.id,
      c.company.name || c.company.domain,
    ]),
  )
  const approve = useMutation({
    mutationFn: () =>
      CompaniesService.approveOutreach({
        path: { profile_id: profileId },
        body: { outreach_ids: [...chosen] },
      }),
    onSuccess: () => {
      showSuccessToast("In coda: l'invio rispetta il tetto giornaliero")
      setChosen(new Set())
      queryClient.invalidateQueries({ queryKey: [K.outreach, profileId] })
    },
    onError: handleError.bind(showErrorToast),
  })
  const items = (outreach.data ?? []).filter(
    (o) => o.status !== "manual" && matchesOutreach(o, byId, filter),
  )
  // «Nessuna candidatura» solo a dati letti: non mentre caricano o se la lettura fallisce (F12)
  if (outreach.isLoading || outreach.isError)
    return (
      <QueryState
        what="le candidature spontanee"
        loading={outreach.isLoading}
        error={outreach.error}
        onRetry={() => outreach.refetch()}
      >
        {null}
      </QueryState>
    )
  if (items.length === 0 && filter.trim())
    return (
      <p className="text-muted-foreground text-sm">
        Nessuna azienda da inviare con «{filter.trim()}».
      </p>
    )
  if (items.length === 0)
    return (
      <EmptyState
        title="Nessuna candidatura spontanea preparata."
        description="Trova aziende nella scheda «Trova» e scegli quelle a cui scrivere."
      />
    )
  return (
    <div className="flex flex-col gap-3 text-sm">
      <ul className="flex flex-col gap-2" data-testid="da-inviare">
        {items.map((o) => (
          <li key={o.id} className="border-t pt-2">
            <div className="flex flex-wrap items-center gap-2">
              {o.status === "draft" && (
                <input
                  type="checkbox"
                  className="size-4"
                  aria-label={`Approva ${names.get(o.company_id) ?? ""}`}
                  checked={chosen.has(o.id ?? "")}
                  onChange={(e) => {
                    const next = new Set(chosen)
                    e.target.checked
                      ? next.add(o.id ?? "")
                      : next.delete(o.id ?? "")
                    setChosen(next)
                  }}
                />
              )}
              <span className="font-medium">
                {names.get(o.company_id) ?? "Azienda"}
              </span>
              <Badge variant="outline">
                {STATUS[o.status ?? ""] ?? o.status}
              </Badge>
              {o.recipient && (
                <span className="text-muted-foreground">{o.recipient}</span>
              )}
            </div>
            {o.outcome && (
              <p className="text-muted-foreground">{outcomeText(o.outcome)}</p>
            )}
            {o.letter && (
              <details>
                <summary className="cursor-pointer">
                  Anteprima della lettera
                </summary>
                <p className="whitespace-pre-line">{o.letter}</p>
              </details>
            )}
          </li>
        ))}
      </ul>
      <Button
        className="self-start"
        disabled={chosen.size === 0 || approve.isPending}
        onClick={() => approve.mutate()}
      >
        Invia selezionate
      </Button>
    </div>
  )
}
