import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { type InsightProposal, InsightsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const TITLE: Record<string, string> = {
  variante: "Usa la variante vincente",
  disattiva_fonte: "Disattiva una fonte senza risultati",
  soglia: "Alza la soglia del punteggio",
  fascia: "Invia nella fascia oraria migliore",
}

function evidence(p: InsightProposal): string {
  const e = (p.evidence ?? {}) as Record<string, string | number>
  if (p.kind === "disattiva_fonte")
    return `${e.fonte}: ${e.candidature} candidature, nessuna risposta positiva`
  if (p.kind === "soglia")
    return `Fascia ${e.fascia}: ${e.positive_fascia}/${e.candidature_fascia} positive contro ${e.positive_superiori}/${e.candidature_superiori} delle fasce superiori`
  return `${e.esperimento}: vince «${e.vincitrice}»`
}

/** Proposte calcolate dai risultati: Applica, Ignora, Annulla. */
export default function Proposals({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const proposals = useQuery({
    queryKey: [K.insightProposals, profileId],
    queryFn: () =>
      InsightsService.proposals({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const act = useMutation({
    mutationFn: ({
      id,
      action,
    }: {
      id: string
      action: "apply" | "ignore" | "revert"
    }) => InsightsService.act({ path: { proposal_id: id, action } }),
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: [K.insightProposals, profileId],
      }),
    onError: handleError.bind(showErrorToast),
  })
  const items = proposals.data ?? []
  if (items.length === 0) return null
  return (
    <Card>
      <CardHeader>
        <CardTitle>Proposte</CardTitle>
      </CardHeader>
      <CardContent
        className="flex flex-col gap-3 text-sm"
        data-testid="proposte"
      >
        {items.map((p) => (
          <div key={p.id} className="flex flex-col gap-1 border-t pt-2">
            <span className="font-medium">{TITLE[p.kind ?? ""] ?? p.kind}</span>
            <span className="text-muted-foreground">{evidence(p)}</span>
            <span className="flex gap-2">
              {p.status === "applied" ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    act.mutate({ id: p.id ?? "", action: "revert" })
                  }
                >
                  Annulla
                </Button>
              ) : (
                <>
                  <Button
                    size="sm"
                    onClick={() =>
                      act.mutate({ id: p.id ?? "", action: "apply" })
                    }
                  >
                    Applica
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      act.mutate({ id: p.id ?? "", action: "ignore" })
                    }
                  >
                    Ignora
                  </Button>
                </>
              )}
            </span>
          </div>
        ))}
      </CardContent>
    </Card>
  )
}
