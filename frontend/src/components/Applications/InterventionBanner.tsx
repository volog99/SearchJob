// «Serve il tuo intervento» (grafica 2026-11-10 §6): avviso in linea con tono di attenzione e l'azione che
// sblocca la candidatura (riprova, invia di nuovo, conferma, allega i documenti). Ognuna prepara l'anteprima: l'invio
// parte solo da «Conferma» nella finestra (decisione del capo del 05/12/2026).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import {
  type ApplicationOut,
  ApplicationsService,
  DocumentsService,
} from "@/client"
import {
  Alert,
  AlertAction,
  AlertDescription,
  AlertTitle,
} from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { K, profileKey } from "@/lib/queryKeys"

export default function InterventionBanner({
  app,
  profileId,
  onPreview,
}: {
  app: ApplicationOut
  profileId: string
  onPreview: (app: ApplicationOut) => void // apre «Controlla prima di inviare»
}) {
  const queryClient = useQueryClient()
  const [chosen, setChosen] = useState<string[]>([])
  const needsId = app.reason?.includes("documento d'identità") ?? false
  const scam = app.reason?.includes("truffa") ?? false
  const maybeSent = app.reason?.includes("già stata inviata") ?? false
  const archive = useQuery({
    queryKey: profileKey(profileId, "archive", ""),
    queryFn: () =>
      DocumentsService.archive({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    enabled: needsId,
  })
  const identity =
    (archive.data ?? []).find((g) => g.category === "identita")?.documents ?? []
  const run = useMutation({
    mutationFn: (body: {
      accept_risk?: boolean
      identity_document_ids?: string[]
      resend?: boolean
    }) =>
      body.accept_risk || body.identity_document_ids?.length || body.resend
        ? ApplicationsService.confirm({
            path: { application_id: app.id },
            body,
          })
        : ApplicationsService.apply({
            path: { profile_id: profileId, job_id: app.job_id },
          }),
    onSuccess: (res) => {
      if (res.data.status === "anteprima") onPreview(res.data) // l'avviso sparisce: la finestra è nella pagina
    },
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.applications, profileId] }),
  })
  const actions = (
    <>
      {!app.sent_at && !maybeSent && (
        <Button
          size="sm"
          variant="outline"
          disabled={run.isPending}
          onClick={() => run.mutate({})}
        >
          Riprova
        </Button>
      )}
      {!app.sent_at && maybeSent && (
        <Button
          size="sm"
          variant="outline"
          disabled={run.isPending}
          onClick={() => run.mutate({ resend: true })}
        >
          Non è arrivata: invia di nuovo
        </Button>
      )}
      {scam && (
        <Button
          size="sm"
          variant="outline"
          disabled={run.isPending}
          onClick={() => run.mutate({ accept_risk: true })}
        >
          Conferma e invia comunque
        </Button>
      )}
      {needsId && (
        <Button
          size="sm"
          disabled={run.isPending || chosen.length === 0}
          onClick={() => run.mutate({ identity_document_ids: chosen })}
        >
          Allega e invia
        </Button>
      )}
    </>
  )
  return (
    <Alert variant="warning">
      <AlertTitle>Serve il tuo intervento</AlertTitle>
      <AlertDescription className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span>
          {app.title} — {app.reason}
        </span>
        {!needsId && actions}
      </AlertDescription>
      {needsId && (
        <fieldset className="col-start-2 mt-2 flex flex-col gap-1">
          <legend className="mb-1">
            Scegli i documenti da allegare. Verranno inviati a{" "}
            <b>{app.recipient ?? "destinatario sconosciuto"}</b>.
          </legend>
          {identity.map((d) => (
            <label key={d.id} className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={chosen.includes(d.id)}
                onChange={(e) =>
                  setChosen(
                    e.target.checked
                      ? [...chosen, d.id]
                      : chosen.filter((x) => x !== d.id),
                  )
                }
              />
              {d.archive_name ?? d.original_name}
            </label>
          ))}
          {identity.length === 0 && (
            <span className="text-muted-foreground">
              Nessun documento d'identità in archivio.
            </span>
          )}
        </fieldset>
      )}
      {needsId && <AlertAction>{actions}</AlertAction>}
    </Alert>
  )
}
