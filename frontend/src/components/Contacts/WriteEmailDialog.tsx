import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useRef, useState } from "react"

import { ContactsService } from "@/client"
import { Alert, AlertDescription } from "@/components/ui/alert"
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

/** «Scrivi email»: bozza facoltativa del Copywriter, invio con l'account del profilo. Con `jobId` è la richiesta
 * di segnalazione per quell'annuncio (spec connettori e carriera §2.6): l'AI scrive solo la bozza, invia l'utente. */
export default function WriteEmailDialog({
  contactId,
  bounced,
  open,
  onOpenChange,
  jobId,
  jobTitle,
}: {
  contactId: string
  bounced: boolean
  open: boolean
  onOpenChange: (open: boolean) => void
  jobId?: string
  jobTitle?: string | null
}) {
  const [subject, setSubject] = useState(
    jobId ? `Segnalazione${jobTitle ? `: ${jobTitle}` : ""}` : "Candidatura",
  )
  const [body, setBody] = useState("")
  const sending = useRef(false) // blocco sincrono contro il doppio clic (regola 51)
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  const draft = useMutation({
    mutationFn: () =>
      (jobId
        ? ContactsService.referralDraft({
            path: { contact_id: contactId },
            body: { job_id: jobId },
          })
        : ContactsService.draftContactEmail({
            path: { contact_id: contactId },
            body: { motivo: subject },
          })
      ).then((r) => r.data),
    onSuccess: (d) => d && setBody(d.text),
    onError: handleError.bind(showErrorToast),
  })
  const send = useMutation({
    mutationFn: () =>
      ContactsService.sendContactEmail({
        path: { contact_id: contactId },
        body: { subject, body },
      }),
    onSuccess: () => {
      showSuccessToast("Email inviata")
      onOpenChange(false)
      setBody("")
      queryClient.invalidateQueries({ queryKey: [K.contact, contactId] })
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      sending.current = false
    },
  })
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent aria-describedby={undefined}>
        <DialogHeader>
          <DialogTitle>
            {jobId ? "Chiedi una segnalazione" : "Scrivi email"}
          </DialogTitle>
        </DialogHeader>
        {bounced && (
          <Alert>
            <AlertDescription>
              L'ultima email a questo indirizzo è rimbalzata: controlla
              l'indirizzo prima di inviare.
            </AlertDescription>
          </Alert>
        )}
        <div className="grid gap-1">
          <Label htmlFor="email-oggetto">Oggetto</Label>
          <Input
            id="email-oggetto"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
          />
        </div>
        <div className="grid gap-1">
          <Label htmlFor="email-testo">Testo</Label>
          <textarea
            id="email-testo"
            className="min-h-40 rounded-md border bg-background p-2 text-sm"
            value={body}
            onChange={(e) => setBody(e.target.value)}
          />
          <p className="text-xs text-muted-foreground">
            La bozza dell'AI non riceve nome né recapiti del contatto.
          </p>
        </div>
        <DialogFooter className="gap-2">
          <Button
            variant="outline"
            disabled={draft.isPending}
            onClick={() => draft.mutate()}
          >
            Bozza
          </Button>
          <Button
            disabled={!body.trim() || send.isPending}
            onClick={() => {
              if (sending.current) return
              sending.current = true
              send.mutate()
            }}
          >
            Invia
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
