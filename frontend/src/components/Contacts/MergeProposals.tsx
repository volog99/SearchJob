import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { type ContactRow, ContactsService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const who = (c: ContactRow) => `${c.title} (${c.email ?? c.phone})`

/** Stesso nome e azienda con recapiti diversi: unione proposta, mai automatica (spec Contatti §5). */
export default function MergeProposals({ profileId }: { profileId: string }) {
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  const pairs = useQuery({
    queryKey: [K.contacts, profileId, "merge"],
    queryFn: () =>
      ContactsService.listMergeProposals({
        path: { profile_id: profileId },
      }).then((r) => r.data),
  })
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: [K.contacts] })
  const merge = useMutation({
    mutationFn: ([keep, drop]: [string, string]) =>
      ContactsService.mergeContacts({ body: { keep_id: keep, drop_id: drop } }),
    onSuccess: () => {
      showSuccessToast("Contatti uniti: nessun recapito è andato perso")
      refresh()
    },
    onError: handleError.bind(showErrorToast),
  })
  const dismiss = useMutation({
    mutationFn: ([a, b]: [string, string]) =>
      ContactsService.dismissMergeProposal({
        body: { keep_id: a, drop_id: b },
      }),
    onSuccess: refresh,
    onError: handleError.bind(showErrorToast),
  })
  if (!pairs.data?.length) return null
  const keep = async (a: ContactRow, b: ContactRow) => {
    if (
      await confirm(
        `Unire ${who(b)} in ${who(a)}? Storico, promemoria e recapiti passano a ${a.title}.`,
      )
    )
      merge.mutate([a.id, b.id])
  }
  return (
    <Card data-testid="proposte-unione">
      <CardContent className="flex flex-col gap-3 p-4 text-sm">
        <h2 className="font-semibold">Forse sono la stessa persona</h2>
        {pairs.data.map(([a, b]) => (
          <div key={`${a.id}-${b.id}`} className="flex flex-col gap-1">
            <span>
              {who(a)} e {who(b)}
            </span>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="outline" onClick={() => keep(a, b)}>
                Tieni {a.email ?? a.phone}
              </Button>
              <Button size="sm" variant="outline" onClick={() => keep(b, a)}>
                Tieni {b.email ?? b.phone}
              </Button>
              <Button
                disabled={dismiss.isPending}
                size="sm"
                variant="ghost"
                aria-label={`Non sono la stessa persona: ${a.title}`}
                onClick={() => dismiss.mutate([a.id, b.id])}
              >
                Non sono la stessa persona
              </Button>
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  )
}
