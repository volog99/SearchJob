import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Zap } from "lucide-react"
import { useRef } from "react"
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
import CommuteLine from "./CommuteLine"
import DiscardDialog from "./DiscardDialog"

type Posting = {
  title?: string
  company?: string
  location?: string
  comune?: string
  apply_channel?: string
  apply_url?: string
}

function scoreColor(score: number) {
  if (score >= 80) return "bg-emerald-100 text-emerald-800"
  if (score >= 60) return "bg-blue-100 text-blue-800"
  return "bg-muted text-foreground"
}

export default function JobCard({
  item,
  profileId,
  applied,
}: {
  item: JobWithMatch
  profileId: string
  applied?: string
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
  const setStatus = useMutation({
    mutationFn: (body: JobStatusIn) =>
      JobsService.setJobStatus({ path: { job_id: jobId }, body }),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: ["jobs", profileId] }),
  })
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
            <div key={p} className="text-sm text-emerald-700">
              ✓ {p}
              {m?.origins?.pros?.[i] === "stima" && (
                <span className="text-xs text-muted-foreground"> (stima)</span>
              )}
            </div>
          ))}
          {(m?.gaps ?? []).slice(0, 3).map((g, i) => (
            <div key={g} className="text-sm text-amber-700">
              △ {g}
              {m?.origins?.gaps?.[i] === "stima" && (
                <span className="text-xs text-muted-foreground"> (stima)</span>
              )}
            </div>
          ))}
        </div>
        <div className="flex w-52 flex-col gap-2">
          {applied ? (
            <div className="rounded-md bg-emerald-50 p-2 text-center text-sm font-semibold text-emerald-700">
              ✓ Candidatura {applied}
            </div>
          ) : (
            <Button onClick={applyOnce} disabled={apply.isPending}>
              <Zap className="size-4" />{" "}
              {scam ? "Candidati (verifica)" : "Candidatura veloce"}
            </Button>
          )}
          <div className="flex gap-2">
            {link && (
              <Button asChild variant="outline" className="flex-1">
                <a href={link} target="_blank" rel="noreferrer">
                  Vedi
                </a>
              </Button>
            )}
            <DiscardDialog
              onDiscard={(reason, note) =>
                setStatus.mutate({ status: "scartato", reason, note })
              }
            />
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() =>
              setStatus.mutate({ status: saved ? "nuovo" : "salvato" })
            }
          >
            {saved ? "★ Salvato" : "☆ Salva"}
          </Button>
        </div>
        <FromNotes kind="job" targetId={jobId} />
      </CardContent>
    </Card>
  )
}
