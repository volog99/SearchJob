import { useMutation, useQueryClient } from "@tanstack/react-query"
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
import { romeInputToIso, romeInputValue } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import CvReport from "./CvReport"
import { downloadIcs } from "./downloadIcs"
import { STATUS } from "./eventLog"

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
  const [open, setOpen] = useState(isDraft(app)) // la bozza si apre da sola: «Elimina bozza» sta qui dentro
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const initial = localInput(app.interview_at)
  const [day, setDay] = useState(initial.slice(0, 10))
  const [time, setTime] = useState(initial.slice(11, 16))
  const when = day && time ? `${day}T${time}` : ""
  const [where, setWhere] = useState(app.interview_location ?? "")
  // durata facoltativa: vuota = non nota (l'agenda mostra solo l'ora d'inizio); il server accetta 5-600
  const [minutes, setMinutes] = useState(
    app.interview_minutes ? String(app.interview_minutes) : "",
  )
  const minutesValue = minutes.trim() ? Number(minutes) : null
  const minutesOk =
    minutesValue === null ||
    (Number.isInteger(minutesValue) && minutesValue >= 5 && minutesValue <= 600)
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: [K.applications, profileId] })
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
          minutes: minutesValue,
        },
      }),
    onSuccess: () => showSuccessToast("Colloquio salvato"),
    onError: handleError.bind(showErrorToast),
    onSettled: refresh,
  })
  const ics = () => downloadIcs(app)
  return (
    <details
      className="border-b p-4 text-sm"
      data-testid="gestione-candidatura"
      open={open}
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary className="cursor-pointer font-semibold">
        Gestisci la candidatura
        <span className="ml-2 text-[13px] font-normal text-muted-foreground">
          stato, colloquio, note, report del CV
        </span>
      </summary>
      <div className="mt-4 flex flex-col gap-5">
        <div className="flex items-center gap-2">
          <span id={`st-${app.id}`} className="font-semibold">
            Stato
          </span>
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
        <CvReport profileId={profileId} jobId={app.job_id} />
        <FromNotes kind="application" targetId={app.id ?? ""} />
        <section
          aria-labelledby={`col-${app.id}`}
          className="flex flex-col gap-2"
        >
          <h3 id={`col-${app.id}`} className="font-semibold">
            Colloquio
          </h3>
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
              <label htmlFor={`ih-${app.id}`}>Ora</label>
              <Input
                id={`ih-${app.id}`}
                type="time"
                lang="it"
                className="w-28"
                value={time}
                onChange={(e) => setTime(e.target.value)}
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
            <div className="flex flex-col gap-1">
              <label htmlFor={`id-${app.id}`}>Durata (minuti)</label>
              <Input
                id={`id-${app.id}`}
                type="number"
                min={5}
                max={600}
                className="w-28"
                placeholder="facoltativa"
                aria-invalid={!minutesOk}
                value={minutes}
                aria-describedby={minutesOk ? undefined : `dur-${app.id}`}
                onChange={(e) => setMinutes(e.target.value)}
              />
              {!minutesOk && (
                <span
                  id={`dur-${app.id}`}
                  role="alert"
                  className="text-destructive text-xs"
                >
                  La durata va da 5 a 600 minuti, oppure lasciala vuota.
                </span>
              )}
            </div>
            <Button
              variant="outline"
              onClick={() => interview.mutate()}
              disabled={!when || !minutesOk || interview.isPending}
            >
              Salva colloquio
            </Button>
            {app.interview_at && (
              <Button onClick={ics}>Scarica evento calendario</Button>
            )}
          </div>
        </section>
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
    </details>
  )
}
