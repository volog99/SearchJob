// «Candidatura veloce» con anteprima e conferma (decisioni del capo del 05/12/2026, collaudo C0c e C0d): la finestra si
// apre subito e mostra l'attesa, poi la candidatura completa come partirà (destinatario, oggetto, testo, ogni allegato
// con ruolo e tipo, per il modulo i dati compilati) e chiede «Confermi l'invio?». Parte solo con «Conferma»; «Annulla»,
// Esc o la chiusura non inviano nulla e la candidatura resta tra le «Da inviare».
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Download, ExternalLink, FileText, Loader2, Mail } from "lucide-react"
import { type ReactNode, useRef, useState } from "react"

import {
  type ApplicationOut,
  type ApplicationPreviewOut,
  ApplicationsService,
} from "@/client"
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
import { formatDate } from "@/lib/dates"
import { downloadDocument } from "@/lib/download"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import LetterEditor from "./LetterEditor"
import useActiveTime from "./useActiveTime"

const ROLES: Record<string, string> = {
  cv: "CV",
  lettera: "Lettera di presentazione",
  identita: "Documento d'identità",
}
const FORMATS: Record<string, string> = {
  "application/pdf": "PDF",
  "image/jpeg": "JPG",
  "image/png": "PNG",
}

/** «CV · PDF»: ruolo e tipo dell'allegato (il tipo dal nome se il formato non è tra i soliti). */
export function fileLabel(
  kind: string | null | undefined,
  mime: string,
  name: string,
) {
  const ext = name.includes(".") ? name.split(".").pop()?.toUpperCase() : null
  return `${ROLES[kind ?? ""] ?? "Allegato"} · ${FORMATS[mime] ?? ext ?? "file"}`
}

function Files({ preview }: { preview: ApplicationPreviewOut }) {
  const files = preview.files?.length
    ? preview.files
    : preview.attachments.map((name) => ({
        name,
        kind: null,
        mime: "",
        document_id: null,
      }))
  return (
    <ul className="flex flex-col gap-1">
      {files.map((f) => (
        <li key={f.name} className="flex items-center gap-2">
          <FileText
            className="size-4 shrink-0 text-muted-foreground"
            aria-hidden
          />
          <span className="flex min-w-0 flex-1 flex-col">
            <span className="break-all">{f.name}</span>
            <span className="text-xs text-muted-foreground">
              {fileLabel(f.kind, f.mime, f.name)}
            </span>
          </span>
          {f.document_id && (
            <Button
              variant="ghost"
              size="sm"
              aria-label={`Scarica ${f.name}`}
              onClick={() => downloadDocument(String(f.document_id), f.name)}
            >
              <Download className="size-4" aria-hidden /> Scarica
            </Button>
          )}
        </li>
      ))}
    </ul>
  )
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      {children}
    </div>
  )
}

function Material({
  preview,
  applicationId,
  editing,
  onEdit,
  onSaved,
  onCancel,
}: {
  preview: ApplicationPreviewOut
  applicationId: string
  editing: boolean
  onEdit: () => void
  onSaved: (out: ApplicationOut) => void
  onCancel: () => void
}) {
  const form = preview.channel === "form"
  return (
    <dl className="flex min-w-0 flex-col gap-3 text-sm">
      <Row label={form ? "Modulo sul sito" : "A"}>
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
      </Row>
      {editing ? (
        <LetterEditor
          key={preview.id}
          applicationId={applicationId}
          previewId={preview.id}
          subject={preview.subject}
          body={preview.body}
          onSaved={onSaved}
          onCancel={onCancel}
        />
      ) : (
        <>
          {preview.subject && (
            <Row label="Oggetto">
              <dd>{preview.subject}</dd>
            </Row>
          )}
          <Row
            label={
              form
                ? "Lettera caricata nel modulo"
                : "Testo dell'email (lettera di presentazione)"
            }
          >
            <dd
              className="max-h-64 overflow-y-auto rounded-md border border-border bg-surface-2 p-3 whitespace-pre-line"
              data-testid="anteprima-testo"
            >
              {preview.body}
            </dd>
            {!form && (
              <dd className="mt-2">
                <Button variant="outline" size="sm" onClick={onEdit}>
                  Modifica titolo e lettera
                </Button>
              </dd>
            )}
          </Row>
        </>
      )}
      <Row label={form ? "File caricati nel modulo" : "Allegati"}>
        <dd>
          <Files preview={preview} />
        </dd>
      </Row>
      {form && (
        <Row label="Campi compilati con il tuo profilo">
          <dd className="flex flex-col gap-1">
            {(preview.fields ?? []).length > 0 && (
              <ul className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5">
                {(preview.fields ?? []).map((f) => (
                  <li key={f.label} className="contents">
                    <span className="text-muted-foreground">{f.label}</span>
                    <span className="break-all">{f.value}</span>
                  </li>
                ))}
              </ul>
            )}
            <p className="text-xs text-muted-foreground">
              Le altre domande prendono le risposte salvate. Se ne manca una o
              il modulo chiede dati sensibili, la candidatura si ferma e te lo
              chiede prima di inviare.
            </p>
          </dd>
        </Row>
      )}
    </dl>
  )
}

/** Il titolo segue lo stato: preparazione, anteprima, inviata, ferma con un motivo, in corso. */
function title(
  waiting: boolean,
  preview: ApplicationPreviewOut | null | undefined,
  app: ApplicationOut | null,
  prepareError: unknown,
) {
  if (waiting) return "Preparo la candidatura"
  if (preview) return "Confermi l'invio?"
  if (app?.status === "inviata") return "Candidatura inviata"
  if (app?.reason || prepareError) return "Candidatura ferma"
  if (app && app.status !== "anteprima") return "Candidatura in corso"
  return "Candidatura non inviata"
}

/** Esito senza anteprima da inviare: già inviata, in corso o ferma con il motivo. */
function Outcome({ app }: { app: ApplicationOut }) {
  if (app.status === "inviata")
    return (
      <Alert variant="success">
        <AlertDescription>
          Candidatura inviata
          {app.sent_at ? ` il ${formatDate(app.sent_at)}` : ""}.
        </AlertDescription>
      </Alert>
    )
  if (app.reason)
    return (
      <Alert variant="warning">
        <AlertDescription>
          Serve il tuo intervento: {app.reason}
        </AlertDescription>
      </Alert>
    )
  if (app.status === "anteprima")
    return (
      <p className="text-sm">
        Questa candidatura non ha un'anteprima da inviare: premi di nuovo
        «Candidatura veloce».
      </p>
    )
  return (
    <p className="text-sm">
      Candidatura in corso: l'esito arriva in Candidature.
    </p>
  )
}

export default function SendPreviewDialog({
  app,
  preparing = false,
  prepareError = null,
  profileId,
  onClose,
}: {
  app: ApplicationOut | null
  preparing?: boolean
  prepareError?: unknown
  profileId: string
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast } = useCustomToast()
  const [after, setAfter] = useState<ApplicationOut | null>(null) // esito di «Conferma» rimasto nella finestra
  const current = after ?? app
  useActiveTime(current?.id ?? null, profileId)
  const sending = useRef(false) // doppio clic: «disabled» arriva solo al render successivo
  const preview = current?.status === "anteprima" ? current.preview : null
  const [editing, setEditing] = useState(false) // titolo e lettera in modifica: «Conferma» aspetta il salvataggio
  const send = useMutation({
    mutationFn: (previewId: string) =>
      ApplicationsService.send({
        path: { application_id: String(current?.id) },
        body: { preview_id: previewId },
      }).then((r) => r.data),
    meta: { errorToast: false }, // l'errore resta nella finestra
    onSuccess: (out) => {
      if (out.status === "inviata") showSuccessToast("Candidatura inviata")
      else if (out.status === "in_compilazione")
        showSuccessToast("Modulo in compilazione: ti avviso quando è inviato")
      else if (out.status === "preparazione")
        // un altro clic l'ha già presa: l'invio è in corso, non è un problema
        showSuccessToast("Invio in corso: l'esito arriva in Candidature")
      else return setAfter(out) // non partita: il motivo si vede qui
      onClose()
    },
    onSettled: () => {
      sending.current = false
      queryClient.invalidateQueries({ queryKey: [K.applications, profileId] })
      queryClient.invalidateQueries({ queryKey: [K.dashboard, profileId] })
    },
  })
  const sendOnce = () => {
    if (sending.current || !preview) return
    sending.current = true
    send.mutate(preview.id)
  }
  const waiting = preparing && !current
  const canConfirm = waiting || Boolean(preview)
  const locked = send.isPending // invio partito: la finestra resta aperta fino all'esito, che non va perso
  return (
    <Dialog open onOpenChange={(o) => !o && !sending.current && onClose()}>
      <DialogContent
        data-testid="anteprima-invio"
        showCloseButton={!locked}
        // un doppio clic su «Candidatura veloce» cadrebbe fuori e la chiuderebbe: si chiude con Annulla, Esc o la X
        onInteractOutside={(e) => e.preventDefault()}
        onEscapeKeyDown={(e) => sending.current && e.preventDefault()}
      >
        <DialogHeader>
          <DialogTitle>
            {title(waiting, preview, current, prepareError)}
          </DialogTitle>
          <DialogDescription>
            {current?.title ?? "Candidatura"}
            {current?.company ? ` — ${current.company}` : ""}. Parte solo con
            «Conferma»; «Annulla» non invia nulla.
          </DialogDescription>
        </DialogHeader>
        {waiting && (
          <p className="flex items-center gap-2 text-sm" role="status">
            <Loader2
              className="size-4 shrink-0 animate-spin text-primary"
              aria-hidden
            />
            Preparo CV e lettera su misura: può richiedere qualche minuto. Se
            chiudi, non parte nulla e la ritrovi in Candidature.
          </p>
        )}
        {Boolean(prepareError) && (
          <Alert variant="destructive">
            <AlertDescription>{errorText(prepareError)}</AlertDescription>
          </Alert>
        )}
        {preview && current?.reason && (
          <Alert variant="warning">
            <AlertDescription>{current.reason}</AlertDescription>
          </Alert>
        )}
        {send.isError && (
          <Alert variant="destructive">
            <AlertDescription>{errorText(send.error)}</AlertDescription>
          </Alert>
        )}
        {preview && (
          <Material
            preview={preview}
            applicationId={String(current?.id)}
            editing={editing}
            onEdit={() => setEditing(true)}
            onSaved={(out) => {
              setAfter(out) // l'anteprima nuova: «Conferma» cita il suo id
              setEditing(false)
            }}
            onCancel={() => setEditing(false)}
          />
        )}
        {current && !preview && <Outcome app={current} />}
        <DialogFooter>
          {canConfirm ? (
            <>
              <Button variant="outline" onClick={onClose} disabled={locked}>
                Annulla
              </Button>
              <Button
                onClick={sendOnce}
                disabled={send.isPending || !preview || editing}
                className="min-w-32"
              >
                {send.isPending ? "Invio…" : "Conferma"}
              </Button>
            </>
          ) : (
            <Button variant="outline" onClick={onClose}>
              Ho capito
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
