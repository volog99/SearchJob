// Rete LinkedIn nella rubrica (spec funzioni §2.1, scelta 2b): i contatti importati da Connections.csv sono
// nascosti finché l'utente non li mostra; si tolgono in blocco con la conferma. Senza rete, solo il rimando
// all'importazione; a elenco vuoto si dice quanti sono nascosti.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"

import { ContactsService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { LoadingButton } from "@/components/ui/loading-button"
import { Switch } from "@/components/ui/switch"
import useCustomToast from "@/hooks/useCustomToast"
import { K, refetchAfterWrite } from "@/lib/queryKeys"
import { handleError } from "@/utils"

export default function LinkedInNetwork({
  profileId,
  shown,
  empty,
  onShow,
}: {
  profileId: string
  shown: boolean
  empty: boolean // l'elenco visibile è vuoto
  onShow: (on: boolean) => void
}) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  // sotto [K.contacts]: import e rimozione, che rileggono i contatti, rileggono anche questo numero
  const size = useQuery({
    queryKey: [K.contacts, profileId, "rete-linkedin"],
    queryFn: () =>
      ContactsService.linkedinNetworkSize({
        path: { profile_id: profileId },
      }).then((r) => r.data.count),
    enabled: Boolean(profileId),
  })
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
  const count = size.data ?? 0
  if (size.isLoading) return null
  if (count === 0 && !shown)
    return (
      <p className="text-muted-foreground text-sm">
        Hai le connessioni di LinkedIn?{" "}
        <Link to="/profilo" className="underline">
          Importa le connessioni
        </Link>{" "}
        dal Profilo («Importa da LinkedIn o Europass»): restano nascoste finché
        non le mostri.
      </p>
    )
  return (
    <div className="flex flex-wrap items-center gap-3">
      <div className="flex h-9 items-center gap-2">
        <Switch
          id="mostra-rete-linkedin"
          checked={shown}
          onCheckedChange={(on) => onShow(on)}
        />
        <Label htmlFor="mostra-rete-linkedin">
          Mostra la rete LinkedIn ({count})
        </Label>
      </div>
      {!shown && empty && (
        <p className="text-sm">
          {count} {count === 1 ? "contatto" : "contatti"} nella rete LinkedIn
          nascosta:{" "}
          <Button
            variant="link"
            className="h-auto p-0"
            onClick={() => onShow(true)}
          >
            mostrala
          </Button>
        </p>
      )}
      {shown && count > 0 && (
        <LoadingButton
          variant="outline"
          size="sm"
          loading={remove.isPending}
          pendingLabel="Rimuovo…"
          onClick={ask}
        >
          Rimuovi la rete LinkedIn
        </LoadingButton>
      )}
    </div>
  )
}
