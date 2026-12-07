import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { CompaniesService } from "@/client"
import QueryState from "@/components/Common/QueryState"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import { matchesOutreach, outcomeText } from "./companyText"

type Outcome =
  | "contattata"
  | "non_interessata"
  | "da_richiamare"
  | "non_contattare"
const OUTCOMES: [Outcome, string][] = [
  ["contattata", "Fatto: contattata"],
  ["non_interessata", "Non interessata"],
  ["da_richiamare", "Da richiamare"],
  ["non_contattare", "Non contattare"],
]

/** Scheda «Da contattare a mano»: modulo, solo telefono, email rimbalzate. */
export default function ManualTab({
  profileId,
  filter = "",
}: {
  profileId: string
  filter?: string
}) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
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
  const done = useMutation({
    mutationFn: ({ id, outcome }: { id: string; outcome: Outcome }) =>
      CompaniesService.manualOutcome({
        path: { outreach_id: id },
        body: { outcome },
      }),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.outreach, profileId] }),
    onError: handleError.bind(showErrorToast),
  })
  const items = (outreach.data ?? []).filter(
    (o) => o.status === "manual" && matchesOutreach(o, byId, filter),
  )
  // «Niente da contattare» solo a dati letti (F12)
  if (outreach.isLoading || outreach.isError)
    return (
      <QueryState
        what="le aziende da contattare"
        loading={outreach.isLoading}
        error={outreach.error}
        onRetry={() => outreach.refetch()}
      >
        {null}
      </QueryState>
    )
  if (items.length === 0 && filter.trim())
    return (
      <p className="text-sm text-muted-foreground">
        Nessuna azienda da contattare a mano con «{filter.trim()}».
      </p>
    )
  if (items.length === 0)
    return (
      <p className="text-sm text-muted-foreground">
        Niente da contattare a mano.
      </p>
    )
  return (
    <ul
      className="flex flex-col gap-3 text-sm"
      data-testid="da-contattare-a-mano"
    >
      {items.map((o) => {
        const c = byId.get(o.company_id)
        return (
          <li key={o.id} className="border-t pt-2">
            <div className="font-medium">
              {c?.company.name || c?.company.domain || "Azienda"}
            </div>
            <div className="text-muted-foreground">
              {(c?.contacts ?? [])
                .map((k) => `${k.kind}: ${k.value}`)
                .join(" · ") ||
                (c?.company.domain
                  ? `Sito: ${c.company.domain}`
                  : "Nessun contatto trovato")}
              {o.outcome ? ` · ${outcomeText(o.outcome)}` : ""}
            </div>
            <span className="mt-1 flex flex-wrap gap-2">
              {OUTCOMES.map(([outcome, label]) => (
                <Button
                  disabled={done.isPending}
                  key={outcome}
                  size="sm"
                  variant="outline"
                  onClick={() => done.mutate({ id: o.id ?? "", outcome })}
                >
                  {label}
                </Button>
              ))}
            </span>
          </li>
        )
      })}
    </ul>
  )
}
