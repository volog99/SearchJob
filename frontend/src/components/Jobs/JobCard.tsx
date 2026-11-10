import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Zap } from "lucide-react"
import { useRef } from "react"
import { toast } from "sonner"
import {
  ApplicationsService,
  type JobStatusIn,
  JobsService,
  type JobWithMatch,
} from "@/client"
import FromNotes from "@/components/Notes/FromNotes"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import CommuteLine from "./CommuteLine"
import DiscardDialog from "./DiscardDialog"
import { discardedLine } from "./discarded"

type Posting = {
  title?: string
  company?: string
  location?: string
  comune?: string
  apply_channel?: string
  apply_url?: string
}

function scoreColor(score: number) {
  if (score >= 80) return "bg-success-soft text-success"
  if (score >= 60) return "bg-blue-100 text-blue-800"
  return "bg-muted text-foreground"
}

export default function JobCard({
  item,
  profileId,
  applied,
  discarded = false,
}: {
  item: JobWithMatch
  profileId: string
  applied?: string
  discarded?: boolean // nel filtro «Scartati»: solo «Ripristina»
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const job = item.job.data as Posting
  const m = item.match
  const jobId = item.job.id ?? ""
  const scam = (m?.scam_flags ?? []).length > 0
  const sending = useRef(false) // blocco immediato: «disabled» arriva solo al render successivo
  const apply = useMutation({
    mutationFn: () =>
      ApplicationsService.apply({
        path: { profile_id: profileId, job_id: jobId },
      }),
    onSuccess: (res) =>
      res.data.status === "inviata"
        ? showSuccessToast("Candidatura inviata")
        : showErrorToast(`Serve il tuo intervento: ${res.data.reason}`),
    onSettled: () => {
      sending.current = false
      queryClient.invalidateQueries({ queryKey: ["applications", profileId] })
    },
  })
  const applyOnce = () => {
    if (sending.current) return
    sending.current = true
    apply.mutate()
  }
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: ["jobs", profileId] })
  // «Annulla» vive nell'avviso: la scheda scartata non c'è più, quindi niente useMutation qui
  const undo = (previous: JobStatusIn["status"]) =>
    JobsService.setJobStatus({
      path: { job_id: jobId },
      body: { status: previous },
    })
      .catch((err) => showErrorToast(errorText(err)))
      .finally(refresh)
  const changing = useRef(false) // doppio clic su «Ripristina», «Scarta» o «Salva»
  const setStatus = useMutation({
    mutationFn: (body: JobStatusIn) =>
      JobsService.setJobStatus({ path: { job_id: jobId }, body }),
    meta: { errorToast: false }, // l'errore resta nella scheda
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
  const previousRef = useRef<JobStatusIn["status"]>("nuovo")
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
    <Card>
      <CardContent className="flex flex-wrap items-center gap-5 p-5">
        <div
          role="img"
          aria-label={`Affinità ${m?.score ?? 0} su 100`}
          className={`flex size-14 items-center justify-center rounded-full text-xl font-bold ${scoreColor(m?.score ?? 0)}`}
        >
          {m?.score ?? "–"}
        </div>
        <div className="flex min-w-72 flex-1 flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-lg font-semibold">{job.title ?? "Annuncio"}</h3>
            {(m?.scam_flags ?? []).map((f) => (
              <Badge key={f} variant="destructive">
                ⚠ {f}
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
          <div className="text-sm text-muted-foreground">
            {[job.company ?? "Azienda non indicata", job.comune ?? job.location]
              .filter(Boolean)
              .join(" · ")}
          </div>
          <CommuteLine
            profileId={profileId}
            jobId={jobId}
            minutes={item.commute_minutes}
          />
          {(m?.labels ?? []).length > 0 && (
            <div
              className="flex flex-wrap gap-1"
              data-testid="etichette-annuncio"
            >
              {(m?.labels ?? []).map((l) => (
                <Badge
                  key={`${l.kind}-${l.text}`}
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
          {(m?.pros ?? []).slice(0, 3).map((p, i) => (
            <div key={p} className="text-sm text-success">
              ✓ {p}
              {m?.origins?.pros?.[i] === "stima" && (
                <span className="text-xs text-muted-foreground"> (stima)</span>
              )}
            </div>
          ))}
          {(m?.gaps ?? []).slice(0, 3).map((g, i) => (
            <div key={g} className="text-sm text-warning">
              △ {g}
              {m?.origins?.gaps?.[i] === "stima" && (
                <span className="text-xs text-muted-foreground"> (stima)</span>
              )}
            </div>
          ))}
        </div>
        <div className="flex w-52 flex-col gap-2">
          {discarded ? (
            <>
              <p className="text-sm text-muted-foreground">
                {discardedLine(m?.discard_reason, m?.discarded_at)}
              </p>
              <Button
                variant="outline"
                disabled={setStatus.isPending}
                onClick={() => changeStatus({ status: "nuovo" })}
              >
                Ripristina
              </Button>
            </>
          ) : applied ? (
            <div className="rounded-md bg-success-soft p-2 text-center text-sm font-semibold text-success">
              ✓ Candidatura {applied}
            </div>
          ) : (
            <Button onClick={applyOnce} disabled={apply.isPending}>
              <Zap className="size-4" />{" "}
              {scam ? "Candidati (verifica)" : "Candidatura veloce"}
            </Button>
          )}
          <div className="flex gap-2">
            {link && !discarded && (
              <Button asChild variant="outline" className="flex-1">
                <a href={link} target="_blank" rel="noreferrer">
                  Vedi
                </a>
              </Button>
            )}
            {!discarded && (
              <DiscardDialog
                onDiscard={(reason, note) =>
                  changeStatus({ status: "scartato", reason, note })
                }
              />
            )}
          </div>
          {!discarded && (
            <Button
              variant="ghost"
              size="sm"
              disabled={setStatus.isPending}
              onClick={() =>
                changeStatus({ status: saved ? "nuovo" : "salvato" })
              }
            >
              {saved ? "★ Salvato" : "☆ Salva"}
            </Button>
          )}
          {setStatus.isError && (
            <p role="alert" className="text-sm text-destructive">
              {errorText(setStatus.error)}
            </p>
          )}
        </div>
        <FromNotes kind="job" targetId={jobId} />
      </CardContent>
    </Card>
  )
}
