// Esito incerto (spec dell'invio §4.6 e §8): decide il capo. «È partita» chiede conferma; «Prepara di nuovo
// l'invio» prepara soltanto: l'invio parte da «Conferma» nella finestra.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { type ApplicationOut, AutoSendService } from "@/client"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

export default function UncertainBanner({
  app,
  profileId,
  onPreview,
}: {
  app: ApplicationOut
  profileId: string
  onPreview: (app: ApplicationOut) => void
}) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const [asking, setAsking] = useState(false)
  const decide = useMutation({
    mutationFn: (sent: boolean) =>
      AutoSendService.sendDecideOutcome({
        path: { application_id: app.id },
        body: { sent },
      }),
    onSuccess: (res) => {
      if (res.data.status === "anteprima") onPreview(res.data)
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.applications, profileId] }),
  })
  return (
    <Alert variant="warning">
      <AlertTitle>Non so se è partita</AlertTitle>
      <AlertDescription className="flex flex-col gap-2">
        <span>
          {app.reason ??
            "Il sito non ha confermato l'invio: controlla sul sito o nella posta se la candidatura è arrivata."}
        </span>
        <span>
          Prima controlla: se era già partita e la mandi di nuovo, l'azienda la
          riceve due volte.
        </span>
        {asking ? (
          <span className="flex flex-wrap items-center gap-2">
            <span className="w-full">
              La segno come inviata e confermata: non si può annullare.
            </span>
            <Button
              size="sm"
              disabled={decide.isPending}
              onClick={() => decide.mutate(true)}
              autoFocus
            >
              Sì, è partita
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => setAsking(false)}
            >
              Annulla
            </Button>
          </span>
        ) : (
          <span className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => setAsking(true)}>
              È partita
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={decide.isPending}
              onClick={() => decide.mutate(false)}
            >
              Prepara di nuovo l'invio
            </Button>
          </span>
        )}
      </AlertDescription>
    </Alert>
  )
}
