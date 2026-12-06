// Banda «dato da confermare» in cima al Profilo (prototipo): i dati letti dai documenti restano proposte finché
// l'utente non li accetta. «Vedi la fonte» porta alle proposte (e al documento), «Conferma» accetta se ce n'è una sola.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { TriangleAlert } from "lucide-react"

import { ProposalsService } from "@/client"
import { useBusyPoll } from "@/components/Tasks/useActiveTasks"
import { Button } from "@/components/ui/button"
import { profileKey, refreshProfile } from "@/lib/queryKeys"
import { summarize } from "./proposalText"

export default function ProposalsBand({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const poll = useBusyPoll(5000)
  const { data } = useQuery({
    queryKey: profileKey(profileId, "proposals"),
    queryFn: () =>
      ProposalsService.listProposals({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    refetchInterval: poll,
  })
  const accept = useMutation({
    mutationFn: (id: string) =>
      ProposalsService.accept({ path: { proposal_id: id } }),
    onSettled: () => refreshProfile(queryClient, profileId),
  })
  if (!data?.length) return null
  const one = data.length === 1 ? data[0] : null
  const value = (one?.patch as { value?: Record<string, unknown> } | undefined)
    ?.value
  const text = value ? summarize(value) : ""
  return (
    <div
      role="status"
      data-testid="banda-da-confermare"
      className="bg-warning-soft border-warning flex flex-wrap items-center gap-3 rounded-[10px] border px-4 py-3 text-sm"
    >
      <TriangleAlert
        className="text-warning size-4 shrink-0"
        aria-hidden="true"
      />
      <span className="min-w-0 flex-1">
        {one
          ? `1 dato da confermare${text ? `: «${text}»` : ""} viene da un documento o da una tua risposta: finché non confermi, il CV non lo usa.`
          : `${data.length} dati da confermare: vengono dai documenti e dalle tue risposte; finché non li confermi, il CV non li usa.`}
      </span>
      <Button size="sm" variant="ghost" asChild>
        <a href="#profilo-proposte">Vedi la fonte</a>
      </Button>
      {one && (
        <Button
          size="sm"
          variant="outline"
          disabled={accept.isPending}
          onClick={() => accept.mutate(one.id ?? "")}
        >
          Conferma
        </Button>
      )}
    </div>
  )
}
