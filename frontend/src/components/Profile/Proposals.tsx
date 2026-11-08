import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { ProposalsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

const LABELS: Record<string, string> = {
  work: "Aggiungi esperienza",
  education: "Aggiungi titolo di studio",
  skills: "Aggiungi competenza",
  languages: "Aggiungi lingua",
  attestati: "Aggiungi attestato",
  patenti: "Aggiungi patente",
  certificates: "Aggiungi certificazione",
  basics: "Aggiorna dati personali",
}

function summarize(value: Record<string, unknown>): string {
  return Object.entries(value)
    .filter(([k, v]) => k !== "source" && v && typeof v !== "object")
    .map(([, v]) => String(v))
    .join(" · ")
}

export default function Proposals({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { data } = useQuery({
    queryKey: ["profile", profileId, "proposals"],
    queryFn: () =>
      ProposalsService.listProposals({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    refetchInterval: 5000,
  })
  const act = useMutation({
    mutationFn: async ({ id, ok }: { id: string; ok: boolean }) => {
      if (ok) await ProposalsService.accept({ path: { proposal_id: id } })
      else await ProposalsService.reject({ path: { proposal_id: id } })
    },
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: ["profile", profileId] }),
  })
  if (!data?.length) return null
  return (
    <Card>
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
                  <span className="ml-2 text-amber-700">
                    · diverso da quanto già presente
                  </span>
                ) : null}
              </div>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  onClick={() => act.mutate({ id: p.id ?? "", ok: true })}
                >
                  Accetta
                </Button>
                <Button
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
