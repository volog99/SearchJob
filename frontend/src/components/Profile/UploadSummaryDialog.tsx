// Finestra «Dati trovati» a fine caricamento (spec Fase 11 §C): un riquadro per documento con il tipo, dove è
// stato archiviato e i dati entrati nella scheda, ognuno con il suo stato e l'azione sul posto.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  DocumentsService,
  ProposalsService,
  type UploadedDocument,
} from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { profileKey, refreshProfile } from "@/lib/queryKeys"
import { CATEGORY, OPEN_DOCUMENT } from "./documentKind"
import { proposalsTitle, summarizeProposal } from "./proposalText"

const SECTION: Record<string, string> = {
  basics: "Dati personali",
  work: "Esperienze",
  education: "Istruzione",
  skills: "Competenze",
  languages: "Lingue",
  certificates: "Certificazioni",
  patenti: "Patenti",
  attestati: "Attestati",
}

const STATE: Record<string, { label: string; tone: string }> = {
  automatica: { label: "aggiunto", tone: "bg-success-soft text-success" },
  accettata: { label: "aggiunto", tone: "bg-success-soft text-success" },
  in_attesa: { label: "da confermare", tone: "bg-warning-soft text-warning" },
  doppione: { label: "già presente", tone: "bg-muted text-muted-foreground" },
  rifiutata: { label: "scartato", tone: "bg-muted text-muted-foreground" },
  annullata: { label: "tolto", tone: "bg-muted text-muted-foreground" },
}

/** Lettura con l'AI (spec Provider AI liberi §3): dove, e se al cloud è andato solo il testo o l'immagine. */
const AI_READING: Record<string, string> = {
  ai_locale: "sul PC",
  ai_testo: "in cloud (solo il testo)",
  ai_immagine: "in cloud (anche l'immagine)",
}

const ANALYZED: Record<string, string> = { pc: "sul PC", cloud: "in cloud" }

/** L'etichetta di lettura e, se non lo dice già, dove l'AI ha analizzato il testo. */
export function readingQuality(d: UploadedDocument): string {
  const label = readingLabel(d)
  const place = ANALYZED[d.analyzed_on ?? ""]
  return place && !label.includes(place)
    ? `${label} · testo analizzato ${place}`
    : label
}

function readingLabel(d: UploadedDocument): string {
  if (d.status === "errore") return "Non letto"
  if (d.status === "da_confermare")
    return "Da confermare: può essere un documento d'identità"
  const method = d.read_method ?? ""
  const ai = AI_READING[method.replace(/^testo\+/, "")]
  if (ai)
    return method.startsWith("testo+")
      ? `Pagine scansionate lette con l'AI ${ai}`
      : `Letto con l'AI ${ai}`
  if (d.ocr_confidence == null)
    return d.status === "da_verificare" ? "Da verificare" : "Lettura buona"
  if (d.ocr_confidence >= 75) return "Lettura buona"
  return d.ocr_confidence >= 60
    ? "Lettura discreta"
    : "Lettura incerta: controlla i dati"
}

function DocumentBox({
  doc,
  onView,
  onChanged,
}: {
  doc: UploadedDocument
  onView: () => void
  onChanged: () => void
}) {
  const act = useMutation({
    mutationFn: async ({ id, action }: { id: string; action: string }) => {
      const path = { proposal_id: id }
      if (action === "undo") await ProposalsService.undo({ path })
      else if (action === "accept") await ProposalsService.accept({ path })
      else await ProposalsService.reject({ path })
    },
    onSettled: onChanged,
  })
  const local = doc.category === "identita" || doc.category === "salute"
  return (
    <article
      className="flex flex-col gap-2 rounded-xl border p-3"
      data-testid="riquadro-documento"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <b>{doc.doc_type || doc.original_name}</b>{" "}
          <span className="text-muted-foreground">
            · {CATEGORY[doc.category ?? "altro"] ?? doc.category}
          </span>
          <div className="text-sm text-muted-foreground">
            {doc.archive_name
              ? `Archiviato come ${doc.archive_name}`
              : doc.original_name}
            {doc.expiry &&
              ` · scade ${doc.expiry.slice(5, 7)}/${doc.expiry.slice(0, 4)}`}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="outline">{readingQuality(doc)}</Badge>
          <Button size="sm" variant="outline" onClick={onView}>
            Visualizza
          </Button>
        </div>
      </div>
      {doc.status_message && (
        <p className="text-sm text-warning">{doc.status_message}</p>
      )}
      {local && (
        <p className="text-sm">
          Solo sul tuo PC: nessun dato inviato all'AI cloud.
        </p>
      )}
      {Boolean(doc.proposals?.length) && (
        <h3 className="text-sm font-semibold">{proposalsTitle(doc)}</h3>
      )}
      {(doc.proposals ?? []).map((p) => {
        const patch = p.patch as {
          path: string
          value: Record<string, unknown>
        }
        const state = STATE[p.status] ?? STATE.doppione
        return (
          <div
            key={p.id}
            className="flex flex-wrap items-center gap-2 border-t pt-2 text-sm"
          >
            <span className="w-28 text-muted-foreground">
              {SECTION[patch.path] ?? patch.path}
            </span>
            <span className="min-w-40 flex-1">
              {summarizeProposal(patch.path, patch.value) || "—"}
              {p.conflict?.length ? (
                <span className="text-warning">
                  {" "}
                  (diverso da un dato già nella scheda)
                </span>
              ) : null}
            </span>
            <span
              className={`rounded-full px-2 py-0.5 text-xs font-medium ${state.tone}`}
            >
              {state.label}
            </span>
            {p.status === "automatica" && (
              <Button
                size="sm"
                variant="outline"
                disabled={act.isPending}
                onClick={() => act.mutate({ id: p.id, action: "undo" })}
              >
                Annulla
              </Button>
            )}
            {p.status === "in_attesa" && (
              <>
                <Button
                  size="sm"
                  disabled={act.isPending}
                  onClick={() => act.mutate({ id: p.id, action: "accept" })}
                >
                  Accetta
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={act.isPending}
                  onClick={() => act.mutate({ id: p.id, action: "reject" })}
                >
                  Rifiuta
                </Button>
              </>
            )}
          </div>
        )
      })}
      {!local && !doc.proposals?.length && doc.status === "analizzato" && (
        <p className="text-sm text-muted-foreground">
          Nessun dato nuovo per la scheda: il documento è archiviato.
        </p>
      )}
    </article>
  )
}

export default function UploadSummaryDialog({
  profileId,
  batch,
  known = [],
  onClose,
}: {
  profileId: string
  batch: string
  known?: string[]
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const key = profileKey(profileId, "upload", batch)
  const { data } = useQuery({
    queryKey: key,
    queryFn: () =>
      DocumentsService.uploadSummary({
        path: { profile_id: profileId, batch },
      }).then((r) => r.data),
    refetchInterval: (q) => (q.state.data?.done ? false : 2000),
  })
  const docs = data?.documents ?? []
  const open = Boolean(data?.done) && (docs.length > 0 || known.length > 0)
  const refresh = () => refreshProfile(queryClient, profileId)
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>Dati trovati nei documenti</DialogTitle>
          <DialogDescription>
            {docs.length}{" "}
            {docs.length === 1
              ? "documento letto e archiviato"
              : "documenti letti e archiviati"}
            : ecco cosa abbiamo trovato e dove l'abbiamo messo.
          </DialogDescription>
        </DialogHeader>
        {docs.map((d) => (
          <DocumentBox
            key={d.id}
            doc={d}
            onChanged={refresh}
            onView={() => {
              onClose()
              window.dispatchEvent(
                new CustomEvent(OPEN_DOCUMENT, {
                  detail: {
                    id: d.id,
                    name: d.archive_name || d.original_name,
                    category: d.category,
                  },
                }),
              )
            }}
          />
        ))}
        {known.map((name) => (
          <article key={name} className="rounded-xl border p-3 text-sm">
            <b>{name}</b>{" "}
            <span className="text-muted-foreground">
              · già in archivio: nessun dato nuovo
            </span>
          </article>
        ))}
        <DialogFooter>
          <Button onClick={onClose}>Ho capito</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
