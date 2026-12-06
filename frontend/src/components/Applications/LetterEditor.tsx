// Titolo e lettera dell'email, modificabili prima di «Conferma» (ridisegno R8, C22). «Salva» crea un'anteprima nuova:
// «Conferma» invia proprio quella, mai il testo di prima.
import { useMutation } from "@tanstack/react-query"
import { useState } from "react"

import { type ApplicationOut, ApplicationsService } from "@/client"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { errorText } from "@/lib/errorText"

export default function LetterEditor({
  applicationId,
  previewId,
  subject,
  body,
  onSaved,
  onCancel,
}: {
  applicationId: string
  previewId: string
  subject: string | null | undefined
  body: string
  onSaved: (out: ApplicationOut) => void
  onCancel: () => void
}) {
  const [title, setTitle] = useState(subject ?? "")
  const [letter, setLetter] = useState(body)
  const save = useMutation({
    mutationFn: () =>
      ApplicationsService.editPreview({
        path: { application_id: applicationId },
        body: { preview_id: previewId, subject: title, body: letter },
      }).then((r) => r.data),
    meta: { errorToast: false }, // l'errore si vede qui, sotto i campi
    onSuccess: onSaved,
  })
  const empty = !letter.trim()
  return (
    <div className="flex flex-col gap-3" data-testid="modifica-lettera">
      <div className="flex flex-col gap-1">
        <Label htmlFor="lettera-titolo">Oggetto dell'email</Label>
        <Input
          id="lettera-titolo"
          value={title}
          maxLength={300}
          onChange={(e) => setTitle(e.target.value)}
        />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="lettera-testo">Lettera di presentazione</Label>
        <textarea
          id="lettera-testo"
          rows={10}
          className="rounded-[6px] border bg-background p-2 text-sm"
          value={letter}
          aria-invalid={empty}
          onChange={(e) => setLetter(e.target.value)}
        />
        <p className="text-xs text-muted-foreground">
          Salvando, l'anteprima si aggiorna: «Conferma» invia questo testo e gli
          stessi allegati.
        </p>
      </div>
      {save.isError && (
        <Alert variant="destructive">
          <AlertDescription>{errorText(save.error)}</AlertDescription>
        </Alert>
      )}
      <div className="flex gap-2">
        <Button
          size="sm"
          onClick={() => save.mutate()}
          disabled={empty || save.isPending}
        >
          {save.isPending ? "Salvo…" : "Salva le modifiche"}
        </Button>
        <Button
          size="sm"
          variant="outline"
          onClick={onCancel}
          disabled={save.isPending}
        >
          Lascia com'è
        </Button>
      </div>
    </div>
  )
}
