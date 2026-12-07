// Rete LinkedIn nella rubrica (spec funzioni §2.1, scelta 2b): i contatti importati da Connections.csv sono
// nascosti finché l'utente non li mostra; si tolgono in blocco con la conferma.
import { useMutation, useQueryClient } from "@tanstack/react-query"

import { ContactsService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import useCustomToast from "@/hooks/useCustomToast"
import { K, refetchAfterWrite } from "@/lib/queryKeys"
import { handleError } from "@/utils"

export default function LinkedInNetwork({
  profileId,
  shown,
  onShow,
}: {
  profileId: string
  shown: boolean
  onShow: (on: boolean) => void
}) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const remove = useMutation({
    mutationFn: () =>
      ContactsService.removeLinkedinNetwork({
        path: { profile_id: profileId },
      }),
    onSuccess: async ({ data }) => {
      showSuccessToast(data.message) // il numero lo dice il server
      await refetchAfterWrite(queryClient, [K.contacts])
      await refetchAfterWrite(queryClient, [K.knownContacts])
    },
    onError: handleError.bind(showErrorToast),
  })
  const ask = async () => {
    if (
      await confirm({
        title: "Rimuovere la rete LinkedIn?",
        description:
          "Si cancellano tutti i contatti importati da LinkedIn, con note e promemoria. I contatti inseriti a mano o arrivati dagli annunci restano.",
        confirmLabel: "Rimuovi la rete",
      })
    )
      remove.mutate()
  }
  return (
    <div className="flex flex-wrap items-center gap-3">
      <div className="flex h-9 items-center gap-2">
        <Switch
          id="mostra-rete-linkedin"
          checked={shown}
          onCheckedChange={(on) => onShow(on)}
        />
        <Label htmlFor="mostra-rete-linkedin">Mostra la rete LinkedIn</Label>
      </div>
      {shown && (
        <Button
          variant="outline"
          size="sm"
          disabled={remove.isPending}
          onClick={ask}
        >
          Rimuovi la rete LinkedIn
        </Button>
      )}
    </div>
  )
}
