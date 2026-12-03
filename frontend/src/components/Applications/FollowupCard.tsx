import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { type ApplicationOut, ApplicationsService } from "@/client"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

export default function FollowupCard({
  app,
  profileId,
}: {
  app: ApplicationOut
  profileId: string
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [text, setText] = useState(app.followup_draft ?? "")
  const send = useMutation({
    mutationFn: () =>
      ApplicationsService.sendFollowupRoute({
        path: { application_id: app.id },
        body: { text },
      }),
    onSuccess: () => showSuccessToast("Sollecito inviato"),
    onError: handleError.bind(showErrorToast),
    // senza attendere la rilettura: altrimenti il «✓» arriva solo dopo di lei (errore 321)
    onSettled: () => {
      void queryClient.invalidateQueries({
        queryKey: [K.applications, profileId],
      })
    },
  })
  if (app.followup_sent_at || send.isSuccess)
    return <p className="text-sm text-success">✓ Sollecito inviato</p>
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={`fu-${app.id}`} className="text-sm font-medium">
        Testo del sollecito
      </label>
      <textarea
        id={`fu-${app.id}`}
        className="min-h-24 rounded-md border p-2 text-sm"
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      {app.recipient ? (
        <Button
          className="self-start"
          onClick={() => send.mutate()}
          disabled={!text.trim() || send.isPending}
        >
          Invia sollecito
        </Button>
      ) : (
        <p className="text-sm text-muted-foreground">
          Nessuna email dell'azienda: copia il testo e invialo tu.
        </p>
      )}
    </div>
  )
}
