// Dettaglio della candidatura scelta (prototipo `P.candidature`, colonna destra, R8b): stato, titolo, azioni grandi,
// avviso del sollecito fermato, dati principali e cronologia; sotto, la gestione (stato a mano, CV, colloquio, bozza).
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Check, FileText, Send, TriangleAlert } from "lucide-react"

import { type ApplicationOut, ApplicationsService } from "@/client"
import StatusBadge from "@/components/Common/StatusBadge"
import KnownContacts, {
  useKnownContacts,
} from "@/components/Jobs/KnownContacts"
import { Alert, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate, formatShort } from "@/lib/dates"
import { runDownload } from "@/lib/download"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import ApplicationDetail, { isDraft } from "./ApplicationDetail"
import { eventText, mailConfirmation, sendFacts } from "./eventLog"
import FollowupCard from "./FollowupCard"
import InterventionBanner from "./InterventionBanner"
import { nextStepLines } from "./nextStep"
import { outcomeWord, waitsForPreferred } from "./outcome"
import PostingCopy from "./PostingCopy"
import SendFact from "./SendFact"
import UncertainBanner from "./UncertainBanner"
import useActiveTime from "./useActiveTime"
import useAppEvents from "./useAppEvents"

/** Motivo per cui un sollecito si è fermato prima di partire (l'ultimo evento di sollecito è un'interruzione). */
export function stoppedFollowup(
  events: { kind: string; detail?: string | null }[],
  app: Pick<ApplicationOut, "followup_sent_at">,
): string | null {
  if (app.followup_sent_at) return null
  const last = [...events]
    .reverse()
    .find((e) => e.kind.startsWith("sollecito_"))
  return last?.kind === "sollecito_non_riuscito"
    ? (last.detail ?? "Il sollecito non è partito.")
    : null
}

const Row = ({
  label,
  children,
}: {
  label: string
  children: React.ReactNode
}) => (
  <>
    <dt className="text-muted-foreground">{label}</dt>
    <dd className="min-w-0 [overflow-wrap:anywhere]">{children}</dd>
  </>
)

export default function ApplicationPane({
  app,
  profileId,
  onPreview,
  onDeleted,
  measure = false,
}: {
  app: ApplicationOut
  profileId: string
  onPreview: (app: ApplicationOut) => void
  onDeleted: () => void
  measure?: boolean // scelta dal capo, non mostrata da sé come prima: si conta il tempo
}) {
  useActiveTime(measure ? app.id : null, profileId)
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const events = useAppEvents(app.id)
  const step = nextStepLines(app)
  const stopped = stoppedFollowup(events.data ?? [], app)
  const confirmedAt = mailConfirmation(events.data ?? [])
  const confirm = useMutation({
    mutationFn: () =>
      ApplicationsService.confirm({
        path: { application_id: app.id },
        body: {},
      }),
    onError: handleError.bind(showErrorToast),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.applications, profileId] }),
  })
  const shot = (id: string) =>
    runDownload(`schermata:${id}`, async () => {
      const res = await ApplicationsService.eventScreenshot({
        path: { event_id: id },
        responseType: "blob",
      })
      window.open(URL.createObjectURL(res.data as unknown as Blob), "_blank")
    })
  // il CV com'è partito con la candidatura (R10a): non quello di oggi
  const sentCv = () =>
    runDownload(`cv-inviato:${app.id}`, async () => {
      const res = await ApplicationsService.readSentCv({
        path: { application_id: app.id },
        responseType: "blob",
      })
      window.open(URL.createObjectURL(res.data as unknown as Blob), "_blank")
    })
  const draft = isDraft(app)
  const place = [app.company ?? "Azienda non indicata", app.location]
    .filter(Boolean)
    .join(" · ")
  const firstFile = app.attachments[0]
  // il sollecito da rivedere (bozza pronta, non ancora partita) sta subito sotto l'intestazione
  const followup =
    app.status === "inviata" && !!app.followup_draft && !app.followup_sent_at
  const goFollowup = () => {
    const box = document.getElementById(`fu-${app.id}`)
    box?.scrollIntoView?.({ block: "center" })
    box?.focus()
  }
  const known = useKnownContacts(profileId, app.job_id).data
  const contact = app.recipient
    ? known?.find(
        (c) => c.email?.toLowerCase() === app.recipient?.toLowerCase(),
      )
    : undefined
  return (
    <div className="flex flex-col text-sm" data-testid="dettaglio-candidatura">
      <div className="border-b p-4">
        <StatusBadge status={app.status} selfReported={app.self_reported} />
        <h2 className="mt-2 text-base leading-6 font-semibold">
          {app.title ?? "Candidatura"}
        </h2>
        <p className="text-foreground-secondary">{place}</p>
        <div className="mt-4 flex flex-wrap gap-2">
          {app.status === "anteprima" && (
            <Button size="lg" onClick={() => onPreview(app)}>
              <Send aria-hidden="true" />
              {waitsForPreferred(app)
                ? "Conferma e invia"
                : "Controlla e invia"}
            </Button>
          )}
          {followup && (
            <Button size="lg" onClick={goFollowup}>
              <Send aria-hidden="true" />
              Rivedi il sollecito
            </Button>
          )}
          {app.status === "pronta" && (
            <Button
              size="lg"
              disabled={confirm.isPending}
              onClick={() => confirm.mutate()}
            >
              <Check aria-hidden="true" />
              {waitsForPreferred(app) ? "Conferma e invia" : "Conferma invio"}
            </Button>
          )}
          {app.status === "colloquio" && (
            <Button size="lg" asChild>
              <Link to="/candidatura/colloquio/$id" params={{ id: app.id }}>
                Prepara il colloquio
              </Link>
            </Button>
          )}
          {app.status === "offerta" && (
            <Button size="lg" asChild>
              <Link to="/candidatura/offerta/$id" params={{ id: app.id }}>
                Valuta l'offerta
              </Link>
            </Button>
          )}
          {!draft && !app.self_reported && (
            <Button
              size="lg"
              variant={
                ["colloquio", "offerta"].includes(app.status) || followup
                  ? "outline"
                  : "default"
              }
              asChild
            >
              <Link to="/annunci" search={{ annuncio: app.job_id }}>
                Apri l'annuncio
              </Link>
            </Button>
          )}
        </div>
      </div>
      {app.outcome === "incerto" && (
        <div className="p-4 pb-0">
          <UncertainBanner
            app={app}
            profileId={profileId}
            onPreview={onPreview}
          />
        </div>
      )}
      {waitsForPreferred(app) && (
        <div className="p-4 pb-0">
          <Alert variant="warning">
            <AlertTitle>Azienda preferita: aspetta la tua conferma</AlertTitle>
          </Alert>
        </div>
      )}
      {app.status === "serve_intervento" && app.outcome !== "incerto" && (
        <div className="p-4 pb-0">
          <InterventionBanner
            app={app}
            profileId={profileId}
            onPreview={onPreview}
          />
        </div>
      )}
      {stopped && (
        <div
          role="alert"
          className="m-4 mb-0 rounded-[10px] border border-warning p-3"
        >
          <p className="flex items-center gap-2 font-semibold">
            <TriangleAlert className="size-4 text-warning" aria-hidden="true" />
            Sollecito fermato prima dell'invio
          </p>
          <p className="my-2 text-[13px] text-foreground-secondary">
            {stopped}
          </p>
          {followup ? (
            <Button size="sm" variant="outline" onClick={goFollowup}>
              Correggi e invia
            </Button>
          ) : (
            <p className="text-[13px] text-muted-foreground">
              Non c'è una bozza da correggere: scrivi tu il sollecito
              all'azienda.
            </p>
          )}
        </div>
      )}
      <dl className="grid grid-cols-[116px_minmax(0,1fr)] gap-x-3 gap-y-2 border-b p-4">
        <Row label="Prossimo passo">
          {step.when !== "—" && `${step.when} · `}
          {step.what}
        </Row>
        <Row label="Inviata">
          {app.sent_at ? formatDate(app.sent_at) : "—"}
          {app.sent_at && ` · ${channelWord(app)}`}
          {app.sent_at && app.sent_by === "da_solo" && " · da solo"}
          {app.self_reported && (
            <span className="block text-[13px] text-muted-foreground">
              {confirmedAt
                ? `Confermata dalla posta il ${formatDate(confirmedAt)}`
                : "Si chiude da sola quando la posta trova la risposta dell'azienda"}
            </span>
          )}
        </Row>
        {outcomeWord(app.outcome) && (
          <Row label="Esito">
            <span
              className={
                app.outcome === "incerto" ? "font-semibold text-warning" : ""
              }
            >
              {outcomeWord(app.outcome)}
            </span>
          </Row>
        )}
        {sendFacts(events.data ?? []).map(([title, detail]) => (
          <Row key={title} label={title}>
            <SendFact title={title} detail={detail} />
          </Row>
        ))}
        <Row label="Azienda">
          {!app.company ? (
            <span className="text-muted-foreground">non indicata</span>
          ) : app.self_reported ? (
            app.company
          ) : (
            // la scheda dell'azienda raccoglie annunci, candidature e contatti (R10a)
            <Link
              to="/aziende"
              search={{ c: app.company }}
              className="underline underline-offset-4"
            >
              {app.company}
            </Link>
          )}
        </Row>
        <Row label="Contatto">
          {!app.recipient ? (
            <span className="text-muted-foreground">non indicato</span>
          ) : contact ? (
            <Link
              to="/contatti"
              search={{ c: contact.id }}
              className="underline underline-offset-4"
            >
              {contact.title}
              <span className="text-muted-foreground"> · {app.recipient}</span>
            </Link>
          ) : (
            app.recipient
          )}
        </Row>
        <Row label="CV usato">
          {firstFile ??
            (draft ? undefined : (
              <span className="text-muted-foreground">—</span>
            ))}
          {draft && (
            <Button
              variant="link"
              size="sm"
              className="h-auto p-0"
              onClick={() => onPreview(app)}
            >
              <FileText aria-hidden="true" />
              Apri il CV
            </Button>
          )}
          {!draft && app.has_cv && (
            <Button
              variant="link"
              size="sm"
              className="h-auto p-0"
              onClick={sentCv}
            >
              <FileText aria-hidden="true" />
              Apri il CV inviato
            </Button>
          )}
        </Row>
        <Row label="Annuncio">
          {app.self_reported ? (
            <span className="text-muted-foreground">
              fatta fuori da SearchJob
            </span>
          ) : (
            <Link
              to="/annunci"
              search={{ annuncio: app.job_id }}
              className="underline underline-offset-4"
            >
              {app.created_at
                ? `salvato il ${formatDate(app.created_at)}`
                : "apri l'annuncio"}
            </Link>
          )}
        </Row>
        {app.note && <Row label="Nota">{app.note}</Row>}
      </dl>
      <ApplicationDetail
        key={app.id}
        app={app}
        profileId={profileId}
        onDeleted={onDeleted}
      />
      {/* sotto «Gestisci»: con la bozza aperta il riquadro resta entro 768 px (R10a) */}
      {app.status === "inviata" && app.followup_draft && (
        <div className="border-b p-4">
          <FollowupCard app={app} profileId={profileId} />
        </div>
      )}
      {!app.self_reported && !draft && <PostingCopy appId={app.id} />}
      {app.company && (
        <div className="border-b p-4 empty:hidden">
          <KnownContacts
            profileId={profileId}
            jobId={app.job_id}
            jobTitle={app.title}
          />
        </div>
      )}
      <div className="border-b p-4">
        <h3 className="font-semibold">Cronologia</h3>
        {events.isError ? (
          <p className="mt-2 text-[13px] text-muted-foreground">
            Non riesco a leggere la cronologia.{" "}
            <button
              type="button"
              className="underline underline-offset-4"
              onClick={() => events.refetch()}
            >
              Riprova
            </button>
          </p>
        ) : (events.data ?? []).length === 0 ? (
          <p className="mt-2 text-[13px] text-muted-foreground">
            {events.isPending ? "Carico…" : "Ancora nessun fatto registrato."}
          </p>
        ) : (
          <ol className="mt-2 grid gap-2">
            {[...(events.data ?? [])].reverse().map((e) => (
              <li key={e.id} className="flex items-start gap-3">
                <span className="w-28 flex-none whitespace-nowrap font-mono text-[13px] text-muted-foreground">
                  {formatShort(e.created_at)}
                </span>
                <span>
                  {eventText(e.kind, e.detail)}
                  {e.screenshot && (
                    <Button variant="link" size="sm" onClick={() => shot(e.id)}>
                      schermata
                    </Button>
                  )}
                </span>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  )
}

function channelWord(app: ApplicationOut): string {
  if (app.self_reported) return "segnata da te"
  return app.channel === "form" ? "modulo" : "email"
}
