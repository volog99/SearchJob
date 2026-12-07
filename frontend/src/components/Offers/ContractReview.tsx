// «Contratto o lettera d'offerta» nella pagina dell'offerta (spec Funzioni prima del collaudo §2.4): si sceglie un
// documento dell'archivio o se ne carica uno (che non va al Lettore di documenti), l'AI estrae le voci con la frase
// citata e il confronto con la legge lo fa il server, senza AI. Nel dubbio sull'identità serve una conferma, ogni volta.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { useRef, useState } from "react"

import { OffersService } from "@/client"
import AiCost, { useAiReady } from "@/components/Common/AiCost"
import DisabledHint from "@/components/Common/DisabledHint"
import { useBusyPoll } from "@/components/Tasks/useActiveTasks"
import { Button } from "@/components/ui/button"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import ContractItems from "./ContractItems"
import {
  type ConsentAsk,
  consentAsk,
  docsPoll,
  readBlock,
} from "./contractRows"

const box = "rounded-[10px] border bg-card"
const ACCEPT = ".pdf,.docx,.doc,.odt,.txt,.jpg,.jpeg,.png,.heic,.webp"

export default function ContractReview({ appId }: { appId: string }) {
  const queryClient = useQueryClient()
  const fileInput = useRef<HTMLInputElement>(null)
  const [picked, setPicked] = useState<string | null>(null)
  const [ask, setAsk] = useState<ConsentAsk | null>(null)
  const [choosing, setChoosing] = useState(false)
  const key = [K.offers, "contract", appId]
  const reading = useQuery({
    queryKey: key,
    queryFn: () =>
      OffersService.contractReading({ path: { application_id: appId } }).then(
        (r) => r.data ?? null,
      ),
    meta: { errorToast: false },
  })
  const poll = useBusyPoll(2000) // mentre il documento caricato si legge
  const docs = useQuery({
    queryKey: [...key, "documents"],
    queryFn: () =>
      OffersService.contractDocuments({
        path: { application_id: appId },
      }).then((r) => r.data),
    refetchInterval: (query) => docsPoll(query.state.data, poll),
    meta: { errorToast: false },
  })
  const list = docs.data ?? []
  const chosenId = picked ?? list[0]?.id ?? ""
  const chosen = list.find((d) => d.id === chosenId)
  const upload = useMutation({
    mutationFn: (file: File) =>
      OffersService.uploadContract({
        path: { application_id: appId },
        body: { file },
      }).then((r) => r.data),
    onMutate: () => setAsk(null), // un file nuovo: la conferma di prima non vale
    onSuccess: (doc) => doc && setPicked(doc.id),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [...key, "documents"] }),
    meta: { errorToast: false },
  })
  const read = useMutation({
    mutationFn: (sent: { documentId: string; consent: boolean }) =>
      OffersService.readContract({
        path: { application_id: appId },
        body: { document_id: sent.documentId, consent: sent.consent },
      }).then((r) => r.data),
    onMutate: () => setAsk(null),
    onSuccess: (data) => {
      queryClient.setQueryData(key, data)
      setChoosing(false)
    },
    onError: (e, sent) => setAsk(consentAsk(e, sent.documentId)),
    meta: { errorToast: false },
  })
  const aiReady = useAiReady("lettore_contratto")
  const block = readBlock(chosen, list.length > 0, aiReady)
  const busy = read.isPending || upload.isPending
  const review = reading.data
  // finché l'esito salvato non è arrivato la scelta non compare: altrimenti lampeggia e sparisce
  const showChooser = !reading.isPending && (!review || choosing)
  const readError = read.isError && !ask ? errorText(read.error) : null
  return (
    <section aria-labelledby="contratto" className={box}>
      <div className="flex flex-wrap items-center gap-2 border-b p-4">
        <h2 id="contratto" className="font-semibold">
          Contratto o lettera d'offerta
        </h2>
        <span className="flex-1 text-[13px] text-muted-foreground">
          Leggo le voci e le confronto con la legge: decidi tu
        </span>
        {review && !choosing && (
          <Button size="sm" variant="outline" onClick={() => setChoosing(true)}>
            Leggi un altro documento
          </Button>
        )}
      </div>
      <div className="grid gap-3 p-4">
        {reading.isError ? (
          <p className="text-sm text-muted-foreground">
            Non riesco a leggere l'esito salvato.{" "}
            <button
              type="button"
              className="underline underline-offset-4"
              onClick={() => reading.refetch()}
            >
              Riprova
            </button>
          </p>
        ) : reading.isPending ? (
          <p className="text-sm text-muted-foreground">Carico…</p>
        ) : null}
        {showChooser && (
          <div className="grid gap-2">
            <div className="flex flex-wrap items-end gap-2">
              {list.length > 0 && (
                <div className="grid gap-1">
                  <label htmlFor="documento-contratto" className="text-sm">
                    Documento
                  </label>
                  <select
                    id="documento-contratto"
                    value={chosenId}
                    onChange={(e) => {
                      setPicked(e.target.value)
                      setAsk(null) // la conferma valeva per l'altro documento
                    }}
                    className="border-input bg-background h-8 max-w-72 rounded-md border px-2 text-sm"
                  >
                    {list.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                        {d.ready ? "" : " (in lettura)"}
                      </option>
                    ))}
                  </select>
                </div>
              )}
              <input
                ref={fileInput}
                type="file"
                accept={ACCEPT}
                className="sr-only"
                aria-label="File del contratto o della lettera d'offerta"
                onChange={(e) => {
                  const file = e.target.files?.[0]
                  if (file) upload.mutate(file)
                  e.target.value = ""
                }}
              />
              <Button
                size="sm"
                variant="outline"
                disabled={busy}
                pending={upload.isPending}
                pendingLabel="Carico…"
                onClick={() => fileInput.current?.click()}
              >
                Carica il contratto
              </Button>
              <Button
                size="sm"
                disabled={busy || block !== null}
                aria-describedby={block ? "contratto-spento" : undefined}
                pending={read.isPending}
                pendingLabel="Leggo…"
                onClick={() =>
                  read.mutate({ documentId: chosenId, consent: false })
                }
              >
                Leggi il contratto
              </Button>
              <AiCost aiRole="lettore_contratto" />
              {review && (
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setChoosing(false)}
                >
                  Annulla
                </Button>
              )}
            </div>
            <DisabledHint id="contratto-spento" reason={busy ? null : block} />
            {!aiReady && (
              <Link
                to="/settings/$section"
                params={{ section: "ai" }}
                className="w-fit text-xs underline underline-offset-4"
              >
                Collega un'AI
              </Link>
            )}
            {read.isPending && (
              <p role="status" className="text-[13px] text-muted-foreground">
                Di solito ci vuole meno di un minuto; con l'AI sul PC anche
                qualche minuto.
              </p>
            )}
            <p className="text-[13px] text-muted-foreground">
              Il file caricato qui serve solo a questa lettura: non aggiorna il
              tuo profilo. Documenti d'identità e sanitari non si leggono.
            </p>
            {upload.isError && (
              <p className="text-[13px] text-destructive" role="alert">
                {errorText(upload.error, "Caricamento non riuscito")}
              </p>
            )}
            {readError && (
              <p className="text-[13px] text-destructive" role="alert">
                {readError}
              </p>
            )}
            {ask && (
              <div
                role="alertdialog"
                aria-labelledby="contratto-conferma"
                className="grid gap-2 rounded-md border border-warning bg-warning-soft p-3"
              >
                <p id="contratto-conferma" className="text-sm font-medium">
                  {ask.detail}
                </p>
                <p className="text-[13px] text-foreground-secondary">
                  A {ask.provider} (cloud) va solo il testo, senza nome, codici
                  e campi personali. La conferma vale solo questa volta.
                </p>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    disabled={busy || !aiReady}
                    onClick={() =>
                      read.mutate({ documentId: ask.documentId, consent: true })
                    }
                  >
                    Invia solo il testo, questa volta
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setAsk(null)}
                  >
                    Annulla
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}
        {review && <ContractItems review={review} />}
      </div>
    </section>
  )
}
