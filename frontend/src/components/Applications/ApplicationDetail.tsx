import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { type ApplicationOut, ApplicationsService } from "@/client"
import FromNotes from "@/components/Notes/FromNotes"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDateTime, romeInputToIso, romeInputValue } from "@/lib/dates"
import { runDownload, saveBlob } from "@/lib/download"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import CvReport from "./CvReport"
import Debrief from "./Debrief"
import { eventText, STATUS } from "./eventLog"
import FollowupCard from "./FollowupCard"
import InterviewPrep from "./InterviewPrep"

export { STATUS }

const MANUAL = [
  "inviata",
  "risposta",
  "colloquio",
  "offerta",
  "rifiutata",
  "ritirata",
] as const
type Manual = (typeof MANUAL)[number]

/** Una bozza è mai partita e ferma: da rivedere, pronta o bloccata con un motivo (non «in corso»). */
export const isDraft = (app: ApplicationOut) =>
  !app.sent_at &&
  ["anteprima", "pronta", "serve_intervento"].includes(app.status)

const localInput = romeInputValue // il campo mostra l'ora di Roma (F10)

export default function ApplicationDetail({
  app,
  profileId,
  onDeleted,
}: {
  app: ApplicationOut
  profileId: string
  onDeleted?: () => void
}) {
  const [confirmDelete, setConfirmDelete] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [when, setWhen] = useState(localInput(app.interview_at))
  const [where, setWhere] = useState(app.interview_location ?? "")
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: [K.applications, profileId] })
  const events = useQuery({
    queryKey: [K.events, app.id],
    queryFn: () =>
      ApplicationsService.listEvents({ path: { application_id: app.id } }).then(
        (r) => r.data,
      ),
  })
  const status = useMutation({
    mutationFn: (value: Manual) =>
      ApplicationsService.setStatus({
        path: { application_id: app.id },
        body: { status: value },
      }),
    onError: handleError.bind(showErrorToast),
    onSettled: refresh,
  })
  const remove = useMutation({
    mutationFn: () =>
      ApplicationsService.deleteDraft({ path: { application_id: app.id } }),
    onSuccess: () => {
      showSuccessToast("Bozza eliminata")
      onDeleted?.()
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      setConfirmDelete(false)
      refresh()
      queryClient.invalidateQueries({ queryKey: [K.dashboard, profileId] })
    },
  })
  const interview = useMutation({
    mutationFn: () =>
      ApplicationsService.setInterview({
        path: { application_id: app.id },
        body: {
          interview_at: romeInputToIso(when) ?? new Date(when).toISOString(),
          location: where || null,
        },
      }),
    onSuccess: () => showSuccessToast("Colloquio salvato"),
    onError: handleError.bind(showErrorToast),
    onSettled: refresh,
  })
  const ics = () =>
    runDownload(`ics:${app.id}`, async () => {
      const res = await ApplicationsService.interviewCalendar({
        path: { application_id: app.id },
        responseType: "blob",
      })
      saveBlob(res.data, `Colloquio_${app.company ?? "azienda"}.ics`)
    })
  const shot = (id: string) =>
    runDownload(`schermata:${id}`, async () => {
      const res = await ApplicationsService.eventScreenshot({
        path: { event_id: id },
        responseType: "blob",
      })
      window.open(URL.createObjectURL(res.data as unknown as Blob), "_blank")
    })
  return (
    <div className="flex flex-col gap-4 bg-muted/30 p-4 text-sm">
      <label className="flex items-center gap-2">
        Stato
        <select
          lang="it"
          className="h-9 rounded-md border border-input bg-background px-2 text-sm"
          value={MANUAL.includes(app.status as Manual) ? app.status : ""}
          onChange={(e) => status.mutate(e.target.value as Manual)}
        >
          {!MANUAL.includes(app.status as Manual) && (
            <option value="">{STATUS[app.status] ?? app.status}</option>
          )}
          {MANUAL.map((s) => (
            <option key={s} value={s}>
              {STATUS[s]}
            </option>
          ))}
        </select>
      </label>
      {isDraft(app) && (
        <div className="flex flex-wrap items-center gap-2">
          {confirmDelete ? (
            <>
              <span>
                Eliminare questa bozza? L'annuncio resta tra gli Annunci.
              </span>
              <Button
                variant="destructive"
                size="sm"
                onClick={() => remove.mutate()}
                disabled={remove.isPending}
              >
                Sì, elimina la bozza
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setConfirmDelete(false)}
              >
                No
              </Button>
            </>
          ) : (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setConfirmDelete(true)}
            >
              Elimina bozza
            </Button>
          )}
        </div>
      )}
      {app.status === "inviata" && app.followup_draft && (
        <FollowupCard app={app} profileId={profileId} />
      )}
      <CvReport profileId={profileId} jobId={app.job_id} />
      <FromNotes kind="application" targetId={app.id ?? ""} />
      {["colloquio", "offerta", "rifiutata"].includes(app.status ?? "") && (
        <Debrief appId={app.id ?? ""} profileId={profileId} />
      )}
      <div className="flex flex-wrap items-end gap-2">
        <div className="flex flex-col gap-1">
          <label htmlFor={`iv-${app.id}`}>Data e ora del colloquio</label>
          <Input
            id={`iv-${app.id}`}
            type="datetime-local"
            lang="it"
            value={when}
            onChange={(e) => setWhen(e.target.value)}
          />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`il-${app.id}`}>Luogo</label>
          <Input
            id={`il-${app.id}`}
            value={where}
            onChange={(e) => setWhere(e.target.value)}
          />
        </div>
        <Button
          variant="outline"
          onClick={() => interview.mutate()}
          disabled={!when || interview.isPending}
        >
          Salva colloquio
        </Button>
        {app.interview_at && (
          <Button onClick={ics}>Scarica evento calendario</Button>
        )}
      </div>
      {["colloquio", "offerta"].includes(app.status) && (
        <InterviewPrep appId={app.id} />
      )}
      <div>
        <b>Storico della candidatura</b>
        <ul className="mt-1 flex flex-col gap-1 text-foreground-secondary">
          {(events.data ?? []).map((e) => (
            <li key={e.id}>
              {formatDateTime(e.created_at)} — {eventText(e.kind, e.detail)}
              {e.screenshot && (
                <Button variant="link" size="sm" onClick={() => shot(e.id)}>
                  schermata
                </Button>
              )}
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
