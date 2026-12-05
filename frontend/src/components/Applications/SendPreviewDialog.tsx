// «Candidatura veloce» con anteprima e conferma (decisione del capo del 05/12/2026): destinatario, oggetto, testo e
// allegati esattamente come partiranno. Parte solo con «Invia davvero»; «Annulla» chiude e non invia nulla.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ExternalLink, FileText, Mail } from "lucide-react"
import { useRef, useState } from "react"

import { type ApplicationOut, ApplicationsService } from "@/client"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"

export default function SendPreviewDialog({
  app,
  profileId,
  onClose,
}: {
  app: ApplicationOut
  profileId: string
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [current, setCurrent] = useState(app)
  const sending = useRef(false) // doppio clic: «disabled» arriva solo al render successivo
  const preview = current.preview
  const send = useMutation({
    mutationFn: (previewId: string) =>
      ApplicationsService.send({
        path: { application_id: current.id },
        body: { preview_id: previewId },
      }).then((r) => r.data),
    meta: { errorToast: false }, // l'errore resta nella finestra
    onSuccess: (out) => {
      if (out.status === "anteprima") return setCurrent(out) // non partita: il motivo si vede qui
      if (out.status === "inviata") showSuccessToast("Candidatura inviata")
      else if (out.status === "in_compilazione")
        showSuccessToast("Modulo in compilazione: ti avviso quando è inviato")
      else if (out.status === "preparazione")
        // un altro clic l'ha già presa: l'invio è in corso, non è un problema
        showSuccessToast("Invio in corso: l'esito arriva in Candidature")
      else
        showErrorToast(
          out.reason
            ? `Serve il tuo intervento: ${out.reason}`
            : "Serve il tuo intervento: apri la candidatura",
        )
      onClose()
    },
    onSettled: () => {
      sending.current = false
      queryClient.invalidateQueries({ queryKey: [K.applications, profileId] })
    },
  })
  const sendOnce = () => {
    if (sending.current || !preview) return
    sending.current = true
    send.mutate(preview.id)
  }
  const form = preview?.channel === "form"
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent data-testid="anteprima-invio">
        <DialogHeader>
          <DialogTitle>Controlla prima di inviare</DialogTitle>
          <DialogDescription>
            {current.title ?? "Candidatura"}
            {current.company ? ` — ${current.company}` : ""}. Parte solo con
            «Invia davvero»; «Annulla» non invia nulla.
          </DialogDescription>
        </DialogHeader>
        {current.reason && (
          <Alert variant="warning">
            <AlertDescription>{current.reason}</AlertDescription>
          </Alert>
        )}
        {send.isError && (
          <Alert variant="destructive">
            <AlertDescription>{errorText(send.error)}</AlertDescription>
          </Alert>
        )}
        {preview ? (
          <dl className="flex min-w-0 flex-col gap-3 text-sm">
            <div className="flex flex-col gap-1">
              <dt className="text-xs font-medium text-muted-foreground">
                {form ? "Modulo sul sito" : "A"}
              </dt>
              <dd className="flex items-center gap-2 break-all">
                {form ? (
                  <a
                    href={preview.recipient}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 underline"
                  >
                    {preview.recipient}
                    <ExternalLink className="size-3" aria-hidden />
                  </a>
                ) : (
                  <>
                    <Mail
                      className="size-4 shrink-0 text-muted-foreground"
                      aria-hidden
                    />
                    {preview.recipient}
                  </>
                )}
              </dd>
            </div>
            {preview.subject && (
              <div className="flex flex-col gap-1">
                <dt className="text-xs font-medium text-muted-foreground">
                  Oggetto
                </dt>
                <dd>{preview.subject}</dd>
              </div>
            )}
            <div className="flex flex-col gap-1">
              <dt className="text-xs font-medium text-muted-foreground">
                {form ? "Lettera caricata nel modulo" : "Testo"}
              </dt>
              <dd
                className="max-h-64 overflow-y-auto rounded-md border border-border bg-surface-2 p-3 whitespace-pre-line"
                data-testid="anteprima-testo"
              >
                {preview.body}
              </dd>
            </div>
            <div className="flex flex-col gap-1">
              <dt className="text-xs font-medium text-muted-foreground">
                Allegati
              </dt>
              <dd>
                <ul className="flex flex-col gap-1">
                  {preview.attachments.map((name) => (
                    <li key={name} className="flex items-center gap-2">
                      <FileText
                        className="size-4 shrink-0 text-muted-foreground"
                        aria-hidden
                      />
                      {name}
                    </li>
                  ))}
                </ul>
              </dd>
            </div>
          </dl>
        ) : (
          <p className="text-sm">
            Questa candidatura non ha un'anteprima da inviare: premi di nuovo
            «Candidatura veloce».
          </p>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Annulla
          </Button>
          <Button
            onClick={sendOnce}
            disabled={send.isPending || !preview}
            className="min-w-32"
          >
            {send.isPending ? "Invio…" : "Invia davvero"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
