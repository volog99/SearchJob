import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { ContactsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"

/** Stesso nome e azienda con recapiti diversi: unione proposta, mai automatica (spec Contatti §5). */
export default function MergeProposals({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const pairs = useQuery({
    queryKey: ["contacts", profileId, "merge"],
    queryFn: () =>
      ContactsService.listMergeProposals({
        path: { profile_id: profileId },
      }).then((r) => r.data),
  })
  const merge = useMutation({
    mutationFn: ([keep, drop]: [string, string]) =>
      ContactsService.mergeContacts({ body: { keep_id: keep, drop_id: drop } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["contacts"] }),
  })
  if (!pairs.data?.length) return null
  return (
    <Card>
      <CardContent className="flex flex-col gap-2 p-4 text-sm">
        <h2 className="font-semibold">Forse sono la stessa persona</h2>
        {pairs.data.map(([a, b]) => (
          <div
            key={`${a.id}-${b.id}`}
            className="flex flex-wrap items-center gap-2"
          >
            <span>
              {a.title} ({a.email ?? a.phone}) e {b.title} ({b.email ?? b.phone}
              )
            </span>
            <Button
              size="sm"
              variant="outline"
              onClick={() => merge.mutate([a.id, b.id])}
            >
              Unisci
            </Button>
          </div>
        ))}
      </CardContent>
    </Card>
  )
}
