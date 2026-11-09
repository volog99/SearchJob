import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import {
  type ApplicationOut,
  ApplicationsService,
  DocumentsService,
} from "@/client"
import { Button } from "@/components/ui/button"

export default function InterventionBanner({
  app,
  profileId,
}: {
  app: ApplicationOut
  profileId: string
}) {
  const queryClient = useQueryClient()
  const [chosen, setChosen] = useState<string[]>([])
  const needsId = app.reason?.includes("documento d'identità") ?? false
  const scam = app.reason?.includes("truffa") ?? false
  const maybeSent = app.reason?.includes("già stata inviata") ?? false
  const archive = useQuery({
    queryKey: ["profile", profileId, "archive", ""],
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
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: ["applications", profileId] }),
  })
  return (
    <div className="flex flex-col gap-3 rounded-lg bg-red-50 p-4 text-sm dark:bg-red-950/30">
      <div>
        <b className="text-red-700">Serve il tuo intervento:</b> {app.title} —{" "}
        {app.reason}
      </div>
      {needsId && (
        <fieldset className="flex flex-col gap-1">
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
      <div className="flex flex-wrap gap-2">
        {!app.sent_at && !maybeSent && (
          <Button
            variant="outline"
            disabled={run.isPending}
            onClick={() => run.mutate({})}
          >
            Riprova
          </Button>
        )}
        {!app.sent_at && maybeSent && (
          <Button
            variant="outline"
            disabled={run.isPending}
            onClick={() => run.mutate({ resend: true })}
          >
            Non è arrivata: invia di nuovo
          </Button>
        )}
        {scam && (
          <Button
            variant="outline"
            disabled={run.isPending}
            onClick={() => run.mutate({ accept_risk: true })}
          >
            Conferma e invia comunque
          </Button>
        )}
        {needsId && (
          <Button
            disabled={run.isPending || chosen.length === 0}
            onClick={() => run.mutate({ identity_document_ids: chosen })}
          >
            Allega e invia
          </Button>
        )}
      </div>
    </div>
  )
}
