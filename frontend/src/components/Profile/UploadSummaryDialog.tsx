// Finestra «Dati trovati» (spec Fase 11 §C, R7b): si apre mentre l'analisi lavora e mostra, per ogni documento, la
// pagina che si legge e i dati divisi per sezione (tre colonne, come nel prototipo), ognuno con il suo stato e
// l'azione sul posto; «Conferma e aggiungi» accetta in una volta i dati da confermare.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Check, Info } from "lucide-react"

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
import { Progress } from "@/components/ui/progress"
import { profileKey, refreshProfile } from "@/lib/queryKeys"
import { ReadingPageView, useReadingPlayback } from "./DocumentReading"
import { CATEGORY, OPEN_DOCUMENT } from "./documentKind"
import { proposalsTitle, summarizeProposal } from "./proposalText"
import { needsCheck, rowsShown } from "./readingPlan"

// stati in cui l'analisi del documento è finita, o ferma fino al clic dell'utente
const FINAL = new Set([
  "analizzato",
  "da_verificare",
  "errore",
  "da_confermare",
])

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

/** Il dato di una proposta come riga: cosa è, da dove viene, com'è finito, e le azioni sul posto. */
function ProposalRow({
  p,
  doc,
  check,
  busy,
  act,
  onView,
}: {
  p: NonNullable<UploadedDocument["proposals"]>[number]
  doc: UploadedDocument
  check: boolean
  busy: boolean
  act: (id: string, action: string) => void
  onView: () => void
}) {
  const patch = p.patch as { path: string; value: Record<string, unknown> }
  const state = STATE[p.status] ?? STATE.doppione
  return (
    <li className="flex flex-col gap-1 border-t py-2 text-sm first:border-t-0">
      <div className="flex flex-wrap items-center gap-2">
        <span className="min-w-40 flex-1 font-medium">
          {summarizeProposal(patch.path, patch.value) || "—"}
          {p.conflict?.length ? (
            <span className="font-normal text-foreground-secondary">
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
      </div>
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        {check ? (
          <>
            <span
              aria-hidden="true"
              className="size-2 rounded-full bg-warning"
            />
            <span>
              Non lo trovo scritto su questa pagina: controllalo sul documento
            </span>
            <Button size="sm" variant="outline" onClick={onView}>
              Verifica
            </Button>
          </>
        ) : (
          <span>
            <Check className="mr-1 inline size-3" aria-hidden="true" />
            da {doc.archive_name || doc.original_name}
          </span>
        )}
        {p.status === "automatica" && (
          <Button
            size="sm"
            variant="outline"
            disabled={busy}
            onClick={() => act(p.id, "undo")}
          >
            Annulla
          </Button>
        )}
        {p.status === "in_attesa" && (
          <>
            <Button
              size="sm"
              disabled={busy}
              onClick={() => act(p.id, "accept")}
            >
              Accetta
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={busy}
              onClick={() => act(p.id, "reject")}
            >
              Rifiuta
            </Button>
          </>
        )}
      </div>
    </li>
  )
}

/** Un documento nella finestra a tre colonne: la pagina che si legge, poi i dati divisi per sezione. La finestra si
 * apre mentre l'analisi lavora: le righe compaiono man mano che la lettura passa sul dato. */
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
  const proposals = doc.proposals ?? []
  const final = FINAL.has(doc.status)
  // i documenti d'identità si vedono solo sul PC e non si «leggono» a schermo con le parole: la pagina resta nascosta
  const pb = useReadingPlayback(
    doc.id,
    `${doc.status}:${proposals.map((p) => `${p.id}${p.status}`).join(",")}`,
    !local,
  )
  const lit = rowsShown(
    pb.fieldsShown,
    proposals.length,
    pb.fields.length,
    pb.reduced,
  )
  const visible = proposals.slice(0, lit)
  const groups = Object.entries(
    visible.reduce<Record<string, typeof visible>>((acc, p) => {
      const key = (p.patch as { path: string }).path
      return { ...acc, [key]: [...(acc[key] ?? []), p] }
    }, {}),
  )
  const half = Math.ceil(groups.length / 2)
  const columns = [groups.slice(0, half), groups.slice(half)]
  const checked = (p: (typeof proposals)[number]) =>
    needsCheck(
      p.patch as { path: string; value: Record<string, unknown> },
      pb.unplaced,
    )
  return (
    <article
      className="flex flex-col gap-3 rounded-xl border p-3"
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
        <p
          className="flex items-start gap-2 rounded-md bg-muted px-3 py-2 text-sm text-foreground-secondary"
          role="status"
        >
          <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          {doc.status_message}
        </p>
      )}
      {local && (
        <p className="text-sm">
          Solo sul tuo PC: nessun dato inviato all'AI cloud.
        </p>
      )}
      {Boolean(proposals.length) && (
        <h3 className="text-sm font-semibold">{proposalsTitle(doc)}</h3>
      )}
      <div className="grid gap-4 md:grid-cols-[minmax(0,320px)_minmax(0,1fr)_minmax(0,1fr)]">
        <section aria-label="Documento" className="flex flex-col gap-2">
          <h4 className="text-sm font-semibold">Documento</h4>
          {local ? (
            <p className="text-sm text-muted-foreground">
              Si vede solo su questo computer: apri «Visualizza».
            </p>
          ) : (
            <ReadingPageView
              pb={pb}
              name={doc.archive_name || doc.original_name}
            />
          )}
        </section>
        {columns.map((col, c) => (
          <section
            // biome-ignore lint/suspicious/noArrayIndexKey: due colonne fisse
            key={c}
            aria-label={c === 0 ? "Dati letti" : "Altri dati letti"}
            aria-live="polite"
            className="flex flex-col gap-3"
          >
            {col.map(([path, rows]) => (
              <div key={path} className="rounded-lg border p-3">
                <div className="flex items-baseline justify-between">
                  <h4 className="text-sm font-semibold">
                    {SECTION[path] ?? path}
                  </h4>
                  <span className="text-xs text-muted-foreground tabular-nums">
                    {rows.length} {rows.length === 1 ? "dato" : "dati"}
                  </span>
                </div>
                <ul>
                  {rows.map((p) => (
                    <ProposalRow
                      key={p.id}
                      p={p}
                      doc={doc}
                      check={checked(p)}
                      busy={act.isPending}
                      act={(id, action) => act.mutate({ id, action })}
                      onView={onView}
                    />
                  ))}
                </ul>
              </div>
            ))}
            {c === 0 && !final && (
              <div className="flex flex-col gap-2 text-sm" role="status">
                <span>
                  {doc.phase
                    ? `${doc.phase[0].toUpperCase()}${doc.phase.slice(1)}…`
                    : "Leggo il documento…"}
                </span>
                <Progress value={doc.progress ?? 0} aria-label="Avanzamento" />
              </div>
            )}
          </section>
        ))}
      </div>
      {!local && !proposals.length && doc.status === "analizzato" && (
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
  // si apre appena i documenti sono caricati: la lettura si vede mentre l'analisi lavora
  const open = docs.length > 0 || known.length > 0
  const done = Boolean(data?.done)
  const refresh = () => refreshProfile(queryClient, profileId)
  const pending = docs.flatMap((d) =>
    (d.proposals ?? []).filter((p) => p.status === "in_attesa"),
  )
  const confirmAll = useMutation({
    mutationFn: async () => {
      for (const p of pending)
        await ProposalsService.accept({ path: { proposal_id: p.id } })
    },
    onSettled: refresh,
  })
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-6xl">
        <DialogHeader>
          <DialogTitle>Dati trovati nei documenti</DialogTitle>
          <DialogDescription>
            {done
              ? `${docs.length} ${docs.length === 1 ? "documento letto e archiviato" : "documenti letti e archiviati"}: ecco cosa abbiamo trovato e dove l'abbiamo messo. Niente entra nel profilo senza il tuo ok, salvo i dati sicuri che si aggiungono da soli e si possono annullare.`
              : "Leggo i documenti sul tuo PC: la pagina e i dati compaiono man mano."}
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
        <DialogFooter className="items-center">
          {done && (
            <span className="mr-auto text-sm text-foreground-secondary">
              {pending.length > 0
                ? `${pending.length} ${pending.length === 1 ? "dato da confermare" : "dati da confermare"}`
                : "Niente da confermare"}
            </span>
          )}
          {pending.length > 0 && (
            <Button
              disabled={!done || confirmAll.isPending}
              onClick={() => confirmAll.mutate()}
            >
              Conferma e aggiungi
            </Button>
          )}
          <Button
            variant={pending.length > 0 ? "outline" : "default"}
            onClick={onClose}
          >
            Ho capito
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
