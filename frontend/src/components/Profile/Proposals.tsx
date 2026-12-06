import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { ProposalsService } from "@/client"
import { useBusyPoll } from "@/components/Tasks/useActiveTasks"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { profileKey, refreshProfile } from "@/lib/queryKeys"
import { LABELS, summarize } from "./proposalText"

export default function Proposals({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const poll = useBusyPoll(5000) // solo mentre lavora qualcosa (P4)
  const { data } = useQuery({
    queryKey: profileKey(profileId, "proposals"),
    queryFn: () =>
      ProposalsService.listProposals({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    refetchInterval: poll,
  })
  const act = useMutation({
    mutationFn: async ({ id, ok }: { id: string; ok: boolean }) => {
      if (ok) await ProposalsService.accept({ path: { proposal_id: id } })
      else await ProposalsService.reject({ path: { proposal_id: id } })
    },
    onSettled: () => refreshProfile(queryClient, profileId),
  })
  if (!data?.length) return null
  return (
    <Card id="profilo-proposte">
      <CardHeader>
        <CardTitle>Proposte da confermare ({data.length})</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        {data.map((p) => {
          const patch = p.patch as {
            path: string
            value: Record<string, unknown>
          }
          return (
            <div
              key={p.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-muted/50 p-3 text-sm"
            >
              <div>
                <b>{LABELS[patch.path] ?? patch.path}</b>{" "}
                {summarize(patch.value)}
                {p.conflict ? (
                  <span className="ml-2 text-warning">
                    · diverso da quanto già presente
                  </span>
                ) : null}
              </div>
              <div className="flex gap-2">
                <Button
                  disabled={act.isPending}
                  size="sm"
                  onClick={() => act.mutate({ id: p.id ?? "", ok: true })}
                >
                  Accetta
                </Button>
                <Button
                  disabled={act.isPending}
                  size="sm"
                  variant="outline"
                  onClick={() => act.mutate({ id: p.id ?? "", ok: false })}
                >
                  Rifiuta
                </Button>
              </div>
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}
