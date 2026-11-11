// Risposta a un'offerta (spec Confronto offerte §2, §4; Profilo a mano §3): il campo c'è sempre,
// si salva da solo come bozza dell'offerta; l'AI è facoltativa e non vede mai la bozza.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useRef, useState } from "react"

import { AiService, OffersService } from "@/client"
import AiCost from "@/components/Common/AiCost"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { errorReason } from "@/components/Settings/useAppSettings"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import useAutosave from "@/hooks/useAutosave"
import { useCopyToClipboard } from "@/hooks/useCopyToClipboard"
import { K } from "@/lib/queryKeys"
import SendReply from "./SendReply"

const MAX_REPLY = 5000 // come il limite del server

export default function Negotiate({
  appId,
  company,
  initialText,
  onClose,
}: {
  appId: string
  company: string | null
  initialText?: string | null // la bozza salvata (details.bozza)
  onClose?: () => void
}) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const [cite, setCite] = useState(false)
  const [text, setText] = useState(initialText ?? "")
  const [error, setError] = useState<string | null>(null)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [copied, copy] = useCopyToClipboard()
  const autosave = useAutosave((bozza) =>
    OffersService.updateOffer({
      path: { application_id: appId },
      body: { bozza },
    }).then(
      () => {
        setSaveError(null)
        queryClient.invalidateQueries({ queryKey: [K.offers] }) // riaprendo, la bozza c'è
      },
      (err) => {
        setSaveError(errorReason(err))
        throw err
      },
    ),
  )
  const edit = (value: string) => {
    setText(value)
    autosave.change(value)
  }
  const connections = useQuery({
    queryKey: [K.ai, "connections"],
    queryFn: () => AiService.listConnections().then((r) => r.data),
  })
  const hasAi = (connections.data ?? []).length > 0
  const drafting = useRef(false) // doppio clic su «Scrivi con l'AI»
  const draft = useMutation({
    mutationFn: () =>
      OffersService.draftReply({
        path: { application_id: appId },
        body: { cite_others: cite },
      }).then((r) => r.data),
    meta: { errorToast: false }, // il messaggio resta nel pannello
    onMutate: () => setError(null),
    onSuccess: (d) => edit(d.text),
    onError: (err) => setError(errorReason(err)),
    onSettled: () => {
      drafting.current = false
    },
  })
  const writeWithAi = async () => {
    if (drafting.current) return
    drafting.current = true
    if (
      text.trim() &&
      !(await confirm("Sostituire il tuo testo con una bozza scritta dall'AI?"))
    ) {
      drafting.current = false
      return
    }
    draft.mutate()
  }
  const status =
    autosave.state === "saving"
      ? "Salvataggio…"
      : autosave.state === "saved"
        ? "Salvato"
        : ""
  return (
    <section className="flex max-w-3xl flex-col gap-3 rounded-lg border p-4">
      <h2 className="text-lg font-semibold">
        Prepara risposta per trattare — {company ?? "offerta"}
      </h2>
      {hasAi ? (
        <>
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={cite}
              onChange={(e) => setCite(e.target.checked)}
            />
            Posso citare le altre proposte (solo la cifra, mai il nome
            dell'azienda)
          </label>
          <div>
            <Button onClick={writeWithAi} disabled={draft.isPending}>
              {draft.isPending ? "Scrivo…" : "Scrivi con l'AI"}
            </Button>
            <AiCost aiRole="copywriter" />
          </div>
        </>
      ) : (
        connections.isSuccess && (
          <p className="text-sm text-muted-foreground">
            Nessuna AI collegata: scrivi qui la risposta. Puoi collegarne una
            nelle Impostazioni.
          </p>
        )
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <div className="flex items-baseline justify-between gap-2">
        <Label htmlFor={`bozza-${appId}`}>La tua risposta</Label>
        <span className="text-xs text-muted-foreground" aria-live="polite">
          {status}
        </span>
      </div>
      <textarea
        id={`bozza-${appId}`}
        rows={7}
        maxLength={MAX_REPLY}
        className="rounded-md border p-2 text-sm"
        placeholder="Scrivi qui la risposta all'azienda. Si salva da sola."
        value={text}
        onChange={(e) => edit(e.target.value)}
      />
      {saveError && (
        <p role="alert" className="text-sm text-destructive">
          Non salvato: {saveError}
        </p>
      )}
      <SendReply appId={appId} company={company} text={text} />
      <div className="flex gap-2">
        <Button
          variant="outline"
          disabled={!text.trim()}
          onClick={() => copy(text)}
        >
          {copied === text ? "Copiato" : "Copia"}
        </Button>
        {onClose && (
          <Button variant="ghost" onClick={onClose}>
            Chiudi
          </Button>
        )}
      </div>
    </section>
  )
}
