import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { ContactsService } from "@/client"
import QuickChoices from "@/components/Common/QuickChoices"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

/** «Segna chiamata»: l'esito diventa un evento dello storico. */
export default function CallDialog({
  contactId,
  open,
  onOpenChange,
}: {
  contactId: string
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const [esito, setEsito] = useState("")
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const save = useMutation({
    mutationFn: () =>
      ContactsService.logContactCall({
        path: { contact_id: contactId },
        body: { esito },
      }),
    onSuccess: () => {
      onOpenChange(false)
      setEsito("")
      queryClient.invalidateQueries({ queryKey: [K.contact, contactId] })
    },
    onError: handleError.bind(showErrorToast),
  })
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent aria-describedby={undefined}>
        <DialogHeader>
          <DialogTitle>Segna chiamata</DialogTitle>
        </DialogHeader>
        <div className="grid gap-1">
          <Label htmlFor="chiamata-esito">Esito</Label>
          <QuickChoices
            label="Esiti frequenti"
            choices={[
              "Non risponde",
              "Richiamare",
              "Colloquio fissato",
              "Mandare il CV",
              "Non interessati",
            ]}
            onPick={setEsito}
          />
          <Input
            id="chiamata-esito"
            value={esito}
            onChange={(e) => setEsito(e.target.value)}
            placeholder="Es. richiamare lunedì"
          />
        </div>
        <DialogFooter>
          <Button disabled={save.isPending} onClick={() => save.mutate()}>
            Salva
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
