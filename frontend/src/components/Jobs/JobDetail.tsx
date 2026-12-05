// Dettaglio dell'annuncio scelto (grafica 2026-11-10 §6): titolo, affinità, punti a favore e lacune, etichette e
// le azioni (candidatura veloce, scarta, salva, apri l'annuncio). Le mutazioni erano in JobCard.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Check, ExternalLink, Star, TriangleAlert, Zap } from "lucide-react"
import { useRef, useState } from "react"
import { toast } from "sonner"

import {
  type ApplicationOut,
  ApplicationsService,
  type JobStatusIn,
  JobsService,
  type JobWithMatch,
} from "@/client"
import SendPreviewDialog from "@/components/Applications/SendPreviewDialog"
import FromNotes from "@/components/Notes/FromNotes"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import { cn } from "@/lib/utils"
import CommuteLine from "./CommuteLine"
import DiscardDialog from "./DiscardDialog"
import { discardedLine } from "./discarded"
import JobAttachments from "./JobAttachments"
import { type Posting, scoreTone } from "./JobRow"
import KnownContacts from "./KnownContacts"
import SimilarJobs from "./SimilarJobs"

function Points({
  items,
  origins,
  tone,
}: {
  items: string[]
  origins?: (string | null)[] | null
  tone: "pro" | "gap"
}) {
  if (!items.length) return null
  const Icon = tone === "pro" ? Check : TriangleAlert
  return (
    <ul className="flex flex-col gap-1">
      {items.map((p, i) => (
        <li
          key={p}
          className={cn(
            "flex items-start gap-2 text-sm",
            tone === "pro" ? "text-success" : "text-warning",
          )}
        >
          <Icon className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <span>
            {p}
            {origins?.[i] === "stima" && (
              <span className="text-xs text-muted-foreground"> (stima)</span>
            )}
          </span>
        </li>
      ))}
    </ul>
  )
}

export default function JobDetail({
  item,
  profileId,
  threshold,
  applied,
  discarded = false,
}: {
  item: JobWithMatch
  profileId: string
  threshold: number
  applied?: string
  discarded?: boolean // nel filtro «Scartati»: solo «Ripristina»
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const job = item.job.data as Posting
  const m = item.match
  const jobId = item.job.id ?? ""
  const score = m?.score ?? 0
  const scam = (m?.scam_flags ?? []).length > 0
  const sending = useRef(false) // blocco immediato: «disabled» arriva solo al render successivo
  const [preview, setPreview] = useState<ApplicationOut | null>(null) // «Invia davvero» (C0c)
  const apply = useMutation({
    mutationFn: () =>
      ApplicationsService.apply({
        path: { profile_id: profileId, job_id: jobId },
      }),
    onSuccess: (res) => {
      if (res.data.status === "anteprima")
        setPreview(res.data) // il clic prepara soltanto: invia la finestra
      else if (res.data.status === "inviata")
        showSuccessToast("Candidatura inviata")
      else showErrorToast(`Serve il tuo intervento: ${res.data.reason}`)
    },
    onSettled: () => {
      sending.current = false
      queryClient.invalidateQueries({ queryKey: [K.applications, profileId] })
    },
  })
  const applyOnce = () => {
    if (sending.current) return
    sending.current = true
    apply.mutate()
  }
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: [K.jobs, profileId] })
  // «Annulla» vive nell'avviso: l'annuncio scartato non è più nell'elenco, quindi niente useMutation qui
  const undo = (previous: JobStatusIn["status"]) =>
    JobsService.setJobStatus({
      path: { job_id: jobId },
      body: { status: previous },
    })
      .catch((err) => showErrorToast(errorText(err)))
      .finally(refresh)
  const changing = useRef(false) // doppio clic su «Ripristina», «Scarta» o «Salva»
  const previousRef = useRef<JobStatusIn["status"]>("nuovo")
  const setStatus = useMutation({
    mutationFn: (body: JobStatusIn) =>
      JobsService.setJobStatus({ path: { job_id: jobId }, body }),
    meta: { errorToast: false }, // l'errore resta nel dettaglio
    onSuccess: (_res, body) => {
      if (body.status === "scartato") {
        const previous = previousRef.current
        toast("Annuncio scartato", {
          duration: 8000,
          action: { label: "Annulla", onClick: () => undo(previous) },
        })
      } else if (discarded) toast.success("Annuncio ripristinato")
    },
    onSettled: () => {
      changing.current = false
      refresh()
    },
  })
  const changeStatus = (body: JobStatusIn) => {
    if (changing.current) return
    changing.current = true
    // lo stato da rimettere con «Annulla» si legge prima della mutazione
    previousRef.current = m?.status === "salvato" ? "salvato" : "nuovo"
    setStatus.mutate(body)
  }
  const saved = m?.status === "salvato"
  const link = item.job.url ?? job.apply_url
  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-start gap-3">
        <span
          role="img"
          aria-label={`Affinità ${score} su 100`}
          className={cn(
            "flex size-11 shrink-0 items-center justify-center rounded-[6px] border font-mono text-base font-semibold tabular-nums",
            scoreTone(score, threshold),
          )}
        >
          {m ? score : "–"}
        </span>
        <div className="flex min-w-0 flex-col gap-0.5">
          <h2 className="text-[17px] font-semibold leading-6">
            {job.title ?? "Annuncio"}
          </h2>
          <p className="text-[13px] text-muted-foreground">
            {[job.company ?? "Azienda non indicata", job.comune ?? job.location]
              .filter(Boolean)
              .join(" · ")}
          </p>
          <CommuteLine
            profileId={profileId}
            jobId={jobId}
            minutes={item.commute_minutes}
          />
        </div>
      </div>
      {(scam || (m?.excluded_reasons ?? []).length > 0) && (
        <div className="flex flex-wrap items-center gap-2">
          {(m?.scam_flags ?? []).map((f) => (
            <Badge key={f} variant="destructive">
              <TriangleAlert aria-hidden="true" /> {f}
            </Badge>
          ))}
          {scam && (
            <a
              href="https://www.commissariatodips.it"
              target="_blank"
              rel="noreferrer"
              className="text-xs text-destructive underline"
            >
              Segnala alla Polizia Postale
            </a>
          )}
          {(m?.excluded_reasons ?? []).map((f) => (
            <Badge key={f} variant="outline">
              {f}
            </Badge>
          ))}
        </div>
      )}
      {(m?.labels ?? []).length > 0 && (
        <div className="flex flex-wrap gap-1" data-testid="etichette-annuncio">
          {(m?.labels ?? []).map((l) => (
            <Badge
              key={`${l.kind}-${l.text}`}
              title={l.help ? String(l.help) : undefined} // perché il segnale conta (T8)
              variant={
                l.kind === "sotto_minimi" || l.kind === "requisito_mancante"
                  ? "destructive"
                  : "outline"
              }
            >
              {String(l.text)}
            </Badge>
          ))}
        </div>
      )}
      {(m?.labels ?? []).some((l) => l.help) && (
        <ul className="flex flex-col gap-0.5 text-xs text-muted-foreground">
          {(m?.labels ?? [])
            .filter((l) => l.help)
            .map((l) => (
              <li key={`${l.kind}-perche`}>
                <span className="font-medium">{String(l.text)}:</span>{" "}
                {String(l.help)}
              </li>
            ))}
        </ul>
      )}
      <Points
        items={(m?.pros ?? []).slice(0, 3)}
        origins={m?.origins?.pros}
        tone="pro"
      />
      <Points
        items={(m?.gaps ?? []).slice(0, 3)}
        origins={m?.origins?.gaps}
        tone="gap"
      />
      <div className="flex flex-col gap-2 border-t pt-4">
        {discarded ? (
          <>
            <p className="text-sm text-muted-foreground">
              {discardedLine(m?.discard_reason, m?.discarded_at)}
            </p>
            <Button
              variant="outline"
              className="self-start"
              disabled={setStatus.isPending}
              onClick={() => changeStatus({ status: "nuovo" })}
            >
              Ripristina
            </Button>
          </>
        ) : (
          <>
            {applied && applied !== "anteprima" ? (
              <Badge tone="success" className="self-start">
                <Check aria-hidden="true" /> Candidatura {applied}
              </Badge>
            ) : (
              <Button
                onClick={applyOnce}
                disabled={apply.isPending}
                className="self-start"
              >
                <Zap className="size-4" />
                {applied === "anteprima"
                  ? "Rivedi e invia"
                  : scam
                    ? "Candidati (verifica)"
                    : "Candidatura veloce"}
              </Button>
            )}
            {preview && (
              <SendPreviewDialog
                app={preview}
                profileId={profileId}
                onClose={() => setPreview(null)}
              />
            )}
            <div className="flex flex-wrap gap-2">
              {link && (
                <Button asChild variant="outline">
                  <a href={link} target="_blank" rel="noreferrer">
                    <ExternalLink className="size-4" /> Apri l'annuncio
                  </a>
                </Button>
              )}
              <DiscardDialog
                onDiscard={(reason, note) =>
                  changeStatus({ status: "scartato", reason, note })
                }
              />
              <Button
                variant="ghost"
                disabled={setStatus.isPending}
                aria-pressed={saved}
                onClick={() =>
                  changeStatus({ status: saved ? "nuovo" : "salvato" })
                }
              >
                <Star
                  className={cn("size-4", saved && "fill-current text-primary")}
                />
                {saved ? "Salvato" : "Salva"}
              </Button>
            </div>
          </>
        )}
        {setStatus.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorText(setStatus.error)}
          </p>
        )}
      </div>
      <JobAttachments
        profileId={profileId}
        jobId={jobId}
        hasUrl={Boolean(item.job.url)}
      />
      <KnownContacts profileId={profileId} jobId={jobId} jobTitle={job.title} />
      <SimilarJobs profileId={profileId} jobId={jobId} />
      <FromNotes kind="job" targetId={jobId} />
    </div>
  )
}
