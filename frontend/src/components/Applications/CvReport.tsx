import { useQuery } from "@tanstack/react-query"

import { CvService } from "@/client"
import CvAtsCheck, { type AtsPdf } from "@/components/Profile/CvAtsCheck"
import CvQuality, { type Quality } from "@/components/Profile/CvQuality"
import { K } from "@/lib/queryKeys"

type Style = {
  rewritten_pct?: number
  avg_sentence_delta?: number
  repeated?: string[]
  warn?: boolean
}

/** CV adattato per questa candidatura: parole chiave aggiunte (evidenziate) e controllo di stile. */
export default function CvReport({
  profileId,
  jobId,
}: {
  profileId: string
  jobId?: string | null
}) {
  const cvs = useQuery({
    queryKey: [K.cv, profileId],
    queryFn: () =>
      CvService.listCv({ path: { profile_id: profileId } }).then((r) => r.data),
    enabled: Boolean(jobId),
  })
  const cv = (cvs.data ?? []).find((c) => c.job_id === jobId)
  const report = (cv?.report ?? {}) as {
    parole_chiave?: string[]
    stile?: Style
    qualita?: Quality
    ats_pdf?: AtsPdf
  }
  const keywords = report.parole_chiave ?? []
  const style = report.stile
  if (!cv) return null
  return (
    <div className="flex flex-col gap-1 text-sm" data-testid="cv-report">
      {keywords.length > 0 && (
        <div className="flex flex-wrap items-center gap-1">
          <span className="text-muted-foreground">
            Parole chiave aggiunte al CV:
          </span>
          {keywords.map((k) => (
            <mark key={k} className="rounded-full bg-accent px-2 py-0.5">
              {k}
            </mark>
          ))}
        </div>
      )}
      {style?.warn && (
        <p className="rounded-md bg-warning-soft px-2 py-1 text-warning">
          Il CV adattato si allontana dal tuo stile: {style.rewritten_pct}% di
          frasi riscritte
          {style.repeated?.length
            ? `, parole ripetute: ${style.repeated.join(", ")}`
            : ""}
          . Controllalo prima di inviarlo.
        </p>
      )}
      <CvAtsCheck check={report.ats_pdf} />
      <CvQuality quality={report.qualita} />
    </div>
  )
}
