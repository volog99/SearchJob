import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { Download, Eye, FileText, Trash2 } from "lucide-react"
import { useEffect, useState } from "react"

import { DocumentsService } from "@/client"
import EmptyState from "@/components/Common/EmptyState"
import Technical from "@/components/Common/Technical"
import { useBusyPoll } from "@/components/Tasks/useActiveTasks"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Progress } from "@/components/ui/progress"
import { useDebounced } from "@/hooks/useDebounced"
import { downloadDocument as download } from "@/lib/download"
import { usePendingDeletes } from "@/lib/pendingDelete"
import { profileKey } from "@/lib/queryKeys"
import DeleteDocumentDialog from "./DeleteDocumentDialog"
import DocumentPreview, { type PreviewDoc } from "./DocumentPreview"
import { CATEGORY, isAnalyzing, OPEN_DOCUMENT } from "./documentKind"
import ManualEntryChooser from "./ManualEntryChooser"
import ReadWithAi from "./ReadWithAi"
import UploadSummaryDialog from "./UploadSummaryDialog"

export default function Archive({ profileId }: { profileId: string }) {
  const [q, setQ] = useState("")
  const [preview, setPreview] = useState<PreviewDoc | null>(null)
  const [toDelete, setToDelete] = useState<PreviewDoc | null>(null)
  const [lastBatch, setLastBatch] = useState<string | null>(null)
  const [chooser, setChooser] = useState(false)
  const openLast = async () => {
    const { data } = await DocumentsService.latestUpload({
      path: { profile_id: profileId },
    })
    if (data?.batch) setLastBatch(data.batch)
  }
  useEffect(() => {
    const open = (e: Event) => setPreview((e as CustomEvent<PreviewDoc>).detail)
    window.addEventListener(OPEN_DOCUMENT, open)
    return () => window.removeEventListener(OPEN_DOCUMENT, open)
  }, [])
  const poll = useBusyPoll(5000) // solo mentre lavora qualcosa (P4)
  const query = useDebounced(q) // una richiesta per pausa, non per tasto (P5)
  const { data } = useQuery({
    queryKey: profileKey(profileId, "archive", query),
    queryFn: () =>
      DocumentsService.archive({
        path: { profile_id: profileId },
        query: { q: query || null },
      }).then((r) => r.data),
    placeholderData: keepPreviousData, // i risultati di prima restano a schermo
    // ogni secondo solo mentre un documento è in analisi (fasi visibili)
    refetchInterval: (query) =>
      (query.state.data ?? []).some((g) => g.documents.some(isAnalyzing))
        ? 1000
        : poll,
  })
  // i documenti in attesa di cancellazione (con Annulla) spariscono subito dall'elenco
  const pending = usePendingDeletes()
  const groups = (data ?? [])
    .map((g) => ({
      ...g,
      documents: g.documents.filter((d) => !pending.has(d.id)),
    }))
    .filter((g) => g.documents.length > 0)
  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
        <CardTitle>Archivio documenti</CardTitle>
        <Button size="sm" variant="outline" onClick={openLast}>
          Ultimo caricamento
        </Button>
      </CardHeader>
      {lastBatch && (
        <UploadSummaryDialog
          key={lastBatch}
          profileId={profileId}
          batch={lastBatch}
          onClose={() => setLastBatch(null)}
        />
      )}
      <CardContent className="flex flex-col gap-3">
        <Input
          aria-label="Cerca documento"
          placeholder="Cerca documento…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        {groups.map((group) => (
          <div key={group.category}>
            <h3 className="mb-1 text-xs font-semibold uppercase text-muted-foreground">
              {CATEGORY[group.category] ?? group.category}
            </h3>
            {group.documents.map((d) => (
              <div
                key={d.id}
                className="flex min-h-11 items-center gap-2 border-t text-sm"
              >
                <FileText
                  className="size-4 text-muted-foreground"
                  aria-hidden="true"
                />
                <span className="flex min-w-0 flex-1 flex-col">
                  <span
                    className="truncate"
                    title={d.archive_name ?? d.original_name ?? undefined}
                  >
                    {d.archive_name ?? d.original_name}
                  </span>
                  {isAnalyzing(d) && (
                    <span
                      className="flex items-center gap-2 text-xs text-muted-foreground"
                      data-testid="fase-documento"
                    >
                      <Progress
                        value={d.progress}
                        className="h-1.5 w-24"
                        aria-label={`Analisi: ${d.progress}%`}
                      />
                      {d.phase}…
                    </span>
                  )}
                  {d.needs_manual && (
                    <span
                      className="flex flex-wrap items-center gap-x-2 text-xs text-muted-foreground"
                      data-testid="documento-illeggibile"
                    >
                      {(d.ocr_confidence ?? 0) > 0
                        ? `Ho letto solo il ${Math.round(d.ocr_confidence ?? 0)}% del testo di questo file: una foto più nitida, dritta e con luce uniforme aiuta.`
                        : "Non riesco a leggere il testo di questo file."}
                      <button
                        type="button"
                        className="text-primary hover:underline touch:min-h-10"
                        onClick={() => setChooser(true)}
                      >
                        Inserisci i dati a mano
                      </button>
                      <Technical>
                        Per le scansioni serve Tesseract (lettura del testo
                        nelle immagini) sul computer.
                      </Technical>
                    </span>
                  )}
                </span>
                {d.status !== "analizzato" && !isAnalyzing(d) && (
                  <Badge
                    variant="outline"
                    title={
                      d.needs_manual
                        ? undefined
                        : (d.status_message ?? undefined)
                    }
                  >
                    {d.status.replace("_", " ")}
                  </Badge>
                )}
                <ReadWithAi doc={d} profileId={profileId} />
                {(group.warnings[d.id] ?? []).map((w) => (
                  <Badge key={w} variant="destructive">
                    {w}
                  </Badge>
                ))}
                <button
                  type="button"
                  aria-label={`Visualizza ${d.archive_name ?? d.original_name}`}
                  className="rounded p-2 hover:bg-muted"
                  onClick={() =>
                    setPreview({
                      id: d.id,
                      name: d.archive_name ?? d.original_name,
                      category: d.category,
                    })
                  }
                >
                  <Eye className="size-4" />
                </button>
                <button
                  type="button"
                  aria-label={`Scarica ${d.archive_name ?? d.original_name}`}
                  className="rounded p-2 hover:bg-muted"
                  onClick={() =>
                    download(d.id, d.archive_name ?? d.original_name)
                  }
                >
                  <Download className="size-4" />
                </button>
                <button
                  type="button"
                  aria-label={`Elimina ${d.archive_name ?? d.original_name}`}
                  className="rounded p-2 text-destructive hover:bg-muted"
                  onClick={() =>
                    setToDelete({
                      id: d.id,
                      name: d.archive_name ?? d.original_name,
                    })
                  }
                >
                  <Trash2 className="size-4" />
                </button>
              </div>
            ))}
          </div>
        ))}
        {data?.length === 0 && (
          <EmptyState
            title="Nessun documento caricato."
            description="Trascina qui sopra CV, attestati e documenti: il profilo si compila da solo."
          />
        )}
      </CardContent>
      <ManualEntryChooser open={chooser} onClose={() => setChooser(false)} />
      <DocumentPreview
        doc={preview}
        onClose={() => setPreview(null)}
        onDownload={(p) => download(p.id, p.name)}
        onDelete={(p) => setToDelete(p)}
      />
      <DeleteDocumentDialog
        doc={toDelete}
        profileId={profileId}
        onClose={() => setToDelete(null)}
        onDeleted={() => setPreview(null)}
      />
    </Card>
  )
}
