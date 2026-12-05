// «Leggi con l'AI» sul documento letto male o non analizzato (spec Provider AI liberi §5.1): con il Lettore di foto
// sul PC parte subito; con un provider in cloud prima la finestra di conferma. La domanda d'identità arriva dal
// server (409 dallo stato salvato), quella sull'immagine intera la fa la pagina per le foto.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import {
  AiService,
  type DocumentAnalyzeIn,
  type DocumentPublic,
  DocumentsService,
} from "@/client"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import { K, refreshProfile } from "@/lib/queryKeys"
import ConsentDialog, {
  type ConsentChoice,
  type ConsentRequest,
} from "./ConsentDialog"
import { isPhoto, previewKind } from "./documentKind"

const PHOTO_READER = "lettore_foto"

/** Letto male o non analizzato: errore, da verificare, da confermare o OCR sotto la soglia. */
export function readsBadly(d: DocumentPublic): boolean {
  if (["da_verificare", "errore", "da_confermare"].includes(d.status))
    return true
  return (
    (d.read_method === "ocr" || d.read_method === "testo+ocr") &&
    (d.ocr_confidence ?? 100) < 60
  )
}

/** Foto o scansione da cui l'OCR non ha letto nulla (stessa regola di `needs_image` nel backend). */
export function noOcrText(d: DocumentPublic): boolean {
  return (
    (isPhoto(d.original_name) || previewKind(d.original_name) === "pdf") &&
    !d.ocr_confidence &&
    !(d.read_method ?? "").startsWith("testo")
  )
}

/** Prima di leggere con il cloud si chiede dell'immagine: per le foto e per le scansioni senza testo. */
export function asksForImage(d: DocumentPublic, cloud: boolean): boolean {
  return (
    cloud &&
    d.status !== "da_confermare" &&
    !d.cloud_image_ok &&
    (isPhoto(d.original_name) || noOcrText(d))
  )
}

type Conflict = {
  response?: { status?: number; data?: Partial<ConsentRequest> }
}

export default function ReadWithAi({
  doc,
  profileId,
}: {
  doc: DocumentPublic
  profileId: string
}) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const [request, setRequest] = useState<ConsentRequest | null>(null)
  const reader = useQuery({
    queryKey: [K.aiEstimate, PHOTO_READER, 1],
    queryFn: () =>
      AiService.readEstimate({ query: { role: PHOTO_READER, calls: 1 } }).then(
        (r) => r.data,
      ),
    staleTime: 60_000,
  })
  const name = doc.archive_name ?? doc.original_name
  const run = useMutation({
    mutationFn: (body?: DocumentAnalyzeIn) =>
      DocumentsService.reanalyze({ path: { document_id: doc.id }, body }),
    onSuccess: () => setRequest(null),
    onError: (e) => {
      const answer = (e as Conflict).response
      if (answer?.status === 409 && answer.data?.ask)
        setRequest({
          ask: answer.data.ask,
          provider: answer.data.provider ?? "AI",
          in_doubt: answer.data.in_doubt ?? false,
        })
      else showErrorToast(errorText(e))
    },
    onSettled: () => refreshProfile(queryClient, profileId),
  })
  const forget = useMutation({
    mutationFn: () =>
      DocumentsService.forgetCloudImage({ path: { document_id: doc.id } }),
    onSettled: () => refreshProfile(queryClient, profileId),
  })
  const start = () => {
    const cloud = reader.data?.available && !reader.data.local
    if (asksForImage(doc, Boolean(cloud)))
      setRequest({ ask: "immagine", provider: reader.data?.provider ?? "AI" })
    else run.mutate(undefined)
  }
  return (
    <>
      {readsBadly(doc) && (
        <button
          type="button"
          className="rounded px-2 text-xs text-primary hover:underline touch:min-h-10"
          onClick={start}
          disabled={run.isPending}
        >
          Leggi con l'AI
        </button>
      )}
      {doc.cloud_image_ok && (
        <button
          type="button"
          className="rounded px-2 text-xs text-muted-foreground hover:underline touch:min-h-10"
          title="Oggi l'immagine intera di questo documento va al cloud senza chiedere"
          onClick={() => forget.mutate()}
          disabled={forget.isPending}
        >
          Non mandare più l'immagine
        </button>
      )}
      <ConsentDialog
        key={request ? "aperta" : "chiusa"} // ogni apertura parte senza risposta alla domanda d'identità
        request={request}
        name={name}
        busy={run.isPending}
        noText={noOcrText(doc)}
        onChoose={(choice: ConsentChoice) => run.mutate(choice)}
        onClose={() => setRequest(null)}
      />
    </>
  )
}
