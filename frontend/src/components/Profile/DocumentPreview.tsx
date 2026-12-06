// Anteprima di un documento nella pagina (spec Fase 9 §1): il file decifrato resta nel browser locale.
import { useQuery } from "@tanstack/react-query"
import { Download, ScanText, Trash2 } from "lucide-react"
import { useEffect, useState } from "react"

import { DocumentsService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet"
import { K } from "@/lib/queryKeys"
import DocumentReading from "./DocumentReading"
import { previewKind } from "./documentKind"

export type PreviewDoc = { id: string; name: string; category?: string | null }

function useBlobUrl(id: string, enabled: boolean) {
  const [url, setUrl] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    if (!enabled) return
    let created: string | null = null
    setUrl(null)
    setError(null)
    DocumentsService.view({ path: { document_id: id }, responseType: "blob" })
      .then((r) => {
        created = URL.createObjectURL(r.data as unknown as Blob)
        setUrl(created)
      })
      .catch((e) =>
        setError(
          e?.response?.status === 409
            ? "Sblocca la cassaforte per vedere il documento."
            : "Anteprima non disponibile: prova a scaricarlo.",
        ),
      )
    return () => {
      if (created) URL.revokeObjectURL(created) // il file decifrato non resta in memoria
    }
  }, [id, enabled])
  return { url, error }
}

export default function DocumentPreview({
  doc,
  onClose,
  onDownload,
  onDelete,
}: {
  doc: PreviewDoc | null
  onClose: () => void
  onDownload: (d: PreviewDoc) => void
  onDelete: (d: PreviewDoc) => void
}) {
  const kind = previewKind(doc?.name ?? "")
  const [reading, setReading] = useState(false)
  // biome-ignore lint/correctness/useExhaustiveDependencies: si torna all'anteprima quando cambia il documento
  useEffect(() => setReading(false), [doc?.id])
  const blob = useBlobUrl(doc?.id ?? "", Boolean(doc) && kind !== "text")
  const text = useQuery({
    queryKey: [K.documentText, doc?.id],
    queryFn: () =>
      DocumentsService.text({ path: { document_id: doc?.id ?? "" } }).then(
        (r) => r.data.text,
      ),
    enabled: Boolean(doc) && kind === "text",
    retry: false,
  })
  const items = useQuery({
    queryKey: [K.documentData, doc?.id],
    queryFn: () =>
      DocumentsService.linkedData({
        path: { document_id: doc?.id ?? "" },
      }).then((r) => r.data),
    enabled: Boolean(doc),
  })
  return (
    <Sheet open={Boolean(doc)} onOpenChange={(o) => !o && onClose()}>
      <SheetContent
        className="flex w-full flex-col gap-3 sm:max-w-2xl"
        data-testid="anteprima-documento"
      >
        <SheetHeader>
          <SheetTitle className="truncate pr-6">{doc?.name}</SheetTitle>
          <SheetDescription>
            {doc?.category === "identita"
              ? "Documento d'identità: si vede solo su questo computer, non va mai all'AI."
              : "Anteprima: il file resta su questo computer."}
          </SheetDescription>
        </SheetHeader>
        <div className="mx-4 min-h-0 flex-1 overflow-auto rounded-md border bg-muted/30">
          {blob.error && (
            <p className="p-4 text-sm text-destructive">{blob.error}</p>
          )}
          {!reading && kind === "pdf" && blob.url && (
            // niente sandbox: Chrome, Edge e Firefox bloccano i PDF negli iframe con sandbox
            <iframe
              title={`Anteprima di ${doc?.name}`}
              src={blob.url}
              className="h-full min-h-[60vh] w-full"
            />
          )}
          {!reading && kind === "image" && blob.url && (
            <img
              src={blob.url}
              alt={`Anteprima di ${doc?.name}`}
              className="mx-auto max-h-[70vh] object-contain"
            />
          )}
          {reading && doc && <DocumentReading id={doc.id} name={doc.name} />}
          {kind === "text" && (
            <pre className="whitespace-pre-wrap p-3 text-sm">
              {text.isError
                ? "Anteprima non disponibile: prova a scaricarlo."
                : (text.data ?? "Carico il testo…")}
            </pre>
          )}
        </div>
        <div className="px-4 text-sm">
          <span className="font-medium">Dati estratti nel profilo</span>
          {(items.data ?? []).length ? (
            <ul className="list-disc pl-5 text-muted-foreground">
              {(items.data ?? []).map((i) => (
                <li key={`${i.section}-${i.index}`}>{i.label}</li>
              ))}
            </ul>
          ) : (
            <p className="text-muted-foreground">
              Nessun dato del profilo viene da questo documento.
            </p>
          )}
        </div>
        <div className="flex gap-2 px-4 pb-4">
          {kind !== "text" && (
            <Button
              variant="outline"
              aria-pressed={reading}
              onClick={() => setReading(!reading)}
            >
              <ScanText className="size-4" />{" "}
              {reading ? "Torna al documento" : "Mostra la lettura"}
            </Button>
          )}
          <Button variant="outline" onClick={() => doc && onDownload(doc)}>
            <Download className="size-4" /> Scarica
          </Button>
          <Button variant="destructive" onClick={() => doc && onDelete(doc)}>
            <Trash2 className="size-4" /> Elimina
          </Button>
        </div>
      </SheetContent>
    </Sheet>
  )
}
