import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { type ApplicationOut, ApplicationsService } from "@/client"
import FromNotes from "@/components/Notes/FromNotes"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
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

/** Orari ogni 30 minuti dalle 07:00 alle 21:00; un orario già salvato fuori griglia si aggiunge. */
function timeSlots(current: string): string[] {
  const slots: string[] = []
  for (let m = 7 * 60; m <= 21 * 60; m += 30) {
    const h = String(Math.floor(m / 60)).padStart(2, "0")
    slots.push(`${h}:${m % 60 === 0 ? "00" : "30"}`)
  }
  return current && !slots.includes(current)
    ? [...slots, current].sort()
    : slots
}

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
  const initial = localInput(app.interview_at)
  const [day, setDay] = useState(initial.slice(0, 10))
  const [time, setTime] = useState(initial.slice(11, 16))
  const when = day && time ? `${day}T${time}` : ""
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
      <div className="flex items-center gap-2">
        <span id={`st-${app.id}`}>Stato</span>
        <Select
          value={MANUAL.includes(app.status as Manual) ? app.status : ""}
          onValueChange={(v) => status.mutate(v as Manual)}
        >
          <SelectTrigger aria-labelledby={`st-${app.id}`} className="w-48">
            <SelectValue placeholder={STATUS[app.status] ?? app.status} />
          </SelectTrigger>
          <SelectContent>
            {MANUAL.map((s) => (
              <SelectItem key={s} value={s}>
                {STATUS[s]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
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
          <label htmlFor={`iv-${app.id}`}>Data del colloquio</label>
          <Input
            id={`iv-${app.id}`}
            type="date"
            lang="it"
            className="w-40"
            value={day}
            onChange={(e) => setDay(e.target.value)}
          />
        </div>
        <div className="flex flex-col gap-1">
          <span id={`ih-${app.id}`}>Ora</span>
          <Select value={time} onValueChange={setTime}>
            <SelectTrigger aria-labelledby={`ih-${app.id}`} className="w-28">
              <SelectValue placeholder="Scegli" />
            </SelectTrigger>
            <SelectContent>
              {timeSlots(time).map((t) => (
                <SelectItem key={t} value={t}>
                  {t}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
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
      {isDraft(app) && (
        <div className="flex flex-wrap items-center gap-2 border-t pt-3">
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
    </div>
  )
}
