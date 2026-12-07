// Dettaglio dell'annuncio scelto (grafica 2026-11-10 §6): titolo, affinità, punti a favore e lacune, etichette e
// le azioni (candidatura veloce, scarta, salva, apri l'annuncio). Le mutazioni erano in JobCard.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Check, ExternalLink, Star, TriangleAlert, Zap } from "lucide-react"
import { useRef } from "react"
import { toast } from "sonner"

import { type JobStatusIn, JobsService, type JobWithMatch } from "@/client"
import useApplications from "@/components/Applications/useApplications"
import { useQuickApply } from "@/components/Applications/useQuickApply"
import FromNotes from "@/components/Notes/FromNotes"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import Quadrant from "@/components/Vote/Quadrant"
import useCustomToast from "@/hooks/useCustomToast"
import { markSave } from "@/hooks/useSaveStatus"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import { cn } from "@/lib/utils"
import { voteFromScore, voteLabel } from "@/lib/vote"
import CommuteLine from "./CommuteLine"
import CompanyCheck from "./CompanyCheck"
import DiscardDialog from "./DiscardDialog"
import { discardedLine } from "./discarded"
import InquiryButton from "./InquiryDialog"
import JobAttachments from "./JobAttachments"
import type { Posting } from "./JobRow"
import KnownContacts from "./KnownContacts"
import SimilarJobs from "./SimilarJobs"
import { SAVED_TOAST_ID, undoSavedJob } from "./saveUndo"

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
  const { showErrorToast } = useCustomToast()
  const job = item.job.data as Posting
  const m = item.match
  const jobId = item.job.id ?? ""
  const vote = voteFromScore(m?.score)
  const thresholdVote = voteFromScore(threshold)
  const scam = (m?.scam_flags ?? []).length > 0
  const quick = useQuickApply(profileId) // crea solo la bozza: l'invio parte da «Conferma» (R8b)
  const draft = useApplications(profileId).data?.find((x) => x.job_id === jobId)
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
  const wasSaved = useRef(false)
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
      } else if (body.status === "salvato" && !wasSaved.current) {
        markSave("saved") // «Salvato alle …» nella barra di stato, con «Le mie azioni» e Annulla (F17, F18)
        queryClient.invalidateQueries({ queryKey: [K.userActions, profileId] }) // la riga nuova compare subito
        toast("Annuncio salvato", {
          id: SAVED_TOAST_ID, // «Le mie azioni» lo chiude quando si apre: un solo Annulla visibile
          duration: 8000,
          action: {
            label: "Annulla",
            onClick: () =>
              undoSavedJob(profileId, jobId, queryClient)
                .then((done) => {
                  if (!done) toast("Non c'è più niente da annullare.")
                })
                .catch((err) => showErrorToast(errorText(err))),
          },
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
    wasSaved.current = m?.status === "salvato"
    setStatus.mutate(body)
  }
  const saved = m?.status === "salvato"
  const link = item.job.url ?? job.apply_url
  return (
    <div className="flex flex-col gap-4">
      {m ? (
        <div className="flex items-center gap-4" data-testid="voto-dettaglio">
          <Quadrant vote={vote} size={64} />
          <div className="flex min-w-0 flex-col gap-1">
            <p className="flex items-baseline gap-1">
              <span className="font-mono text-4xl leading-none font-semibold tabular-nums">
                {vote}
              </span>
              <span className="text-muted-foreground text-sm">/10</span>
            </p>
            <p className="text-foreground-secondary text-sm">
              {voteLabel(vote)} · {m.score} punti
            </p>
            <p className="text-muted-foreground text-xs">
              {vote >= thresholdVote
                ? `Sopra la soglia (voto ${thresholdVote})`
                : `Sotto la soglia (voto ${thresholdVote})`}
            </p>
          </div>
        </div>
      ) : (
        <p className="text-muted-foreground text-sm">Non ancora valutato.</p>
      )}
      <div className="flex min-w-0 flex-col gap-0.5">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 pr-8">
          <h2 className="text-[17px] font-semibold leading-6">
            {job.title ?? "Annuncio"}
          </h2>
          {applied && applied !== "anteprima" && (
            <Badge tone="success" data-testid="stato-annuncio">
              <Check aria-hidden="true" /> Candidatura {applied}
            </Badge>
          )}
        </div>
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
      <InquiryButton key={jobId} jobId={jobId} />
      {m && ((m.pros ?? []).length > 0 || (m.gaps ?? []).length > 0) && (
        <h3 className="text-sm font-semibold">Perché {vote}/10</h3>
      )}
      <Points
        items={(m?.pros ?? []).slice(0, 3)}
        origins={m?.origins?.pros}
        tone="pro"
      />
      <Points
        items={(m?.gaps ?? []).slice(0, 4)}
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
            {applied === "anteprima" ? (
              <Button asChild className="self-start">
                <Link to="/candidature" search={{ app: draft?.id }}>
                  <Zap className="size-4" />
                  Controlla e invia
                </Link>
              </Button>
            ) : applied ? null : (
              <Button
                onClick={() => quick.start(jobId)}
                disabled={quick.pending}
                className="self-start"
              >
                <Zap className="size-4" />
                {scam ? "Candidati (verifica)" : "Candidati"}
              </Button>
            )}
            {!applied && (
              <p className="text-[13px] text-muted-foreground">
                Prepara la bozza con lettera e CV adattati. Non invia nulla:
                controlli e confermi tu.
              </p>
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
      <CompanyCheck profileId={profileId} jobId={jobId} />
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
