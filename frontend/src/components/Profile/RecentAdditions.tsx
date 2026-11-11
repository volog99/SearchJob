// «Ultimi dati aggiunti»: i dati entrati da soli dai documenti, ognuno annullabile (spec Fase 9 §2).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { ProposalsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { profileKey, refreshProfile } from "@/lib/queryKeys"
import { LABELS, summarize } from "./proposalText"

const SHOWN = 10

export default function RecentAdditions({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { data } = useQuery({
    queryKey: profileKey(profileId, "proposals", "automatica"),
    queryFn: () =>
      ProposalsService.listProposals({
        path: { profile_id: profileId },
        query: { status: "automatica" },
      }).then((r) => r.data),
    refetchInterval: 5000,
  })
  const undo = useMutation({
    mutationFn: (id: string) =>
      ProposalsService.undo({ path: { proposal_id: id } }),
    onSettled: () => refreshProfile(queryClient, profileId),
  })
  const recent = (data ?? []).slice(-SHOWN).reverse()
  if (!recent.length) return null
  return (
    <Card data-testid="ultimi-dati">
      <CardHeader>
        <CardTitle>Ultimi dati aggiunti dai documenti</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        {recent.map((p) => {
          const patch = p.patch as {
            path: string
            value: Record<string, unknown>
          }
          return (
            <div
              key={p.id}
              className="flex flex-wrap items-center justify-between gap-2 text-sm"
            >
              <span>
                <b>
                  {(LABELS[patch.path] ?? patch.path).replace(
                    "Aggiungi",
                    "Aggiunta",
                  )}
                </b>{" "}
                {summarize(patch.value)}
              </span>
              <Button
                size="sm"
                variant="outline"
                disabled={undo.isPending}
                onClick={() => undo.mutate(p.id ?? "")}
              >
                Annulla
              </Button>
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}
