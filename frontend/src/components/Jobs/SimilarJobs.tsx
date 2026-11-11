// «Annunci simili» nel dettaglio (spec 2026-11-11 §5.2): affinità calcolata sul PC; senza modello non compare.
import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"

import { AffinityService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { K } from "@/lib/queryKeys"

export default function SimilarJobs({
  profileId,
  jobId,
}: {
  profileId: string
  jobId: string
}) {
  const { data } = useQuery({
    queryKey: [K.similarJobs, profileId, jobId],
    queryFn: () =>
      AffinityService.similarJobs({
        path: { profile_id: profileId, job_id: jobId },
      }).then((r) => r.data),
    enabled: Boolean(profileId && jobId),
    meta: { errorToast: false }, // un aiuto in più: se manca, il dettaglio resta com'è
  })
  if (!data?.length) return null
  return (
    <section aria-labelledby="simili" className="flex flex-col gap-2">
      <h3 id="simili" className="text-sm font-semibold">
        Annunci simili
      </h3>
      <ul className="flex flex-col gap-1 text-sm">
        {data.map((s) => (
          <li key={s.id} className="flex items-center gap-2">
            <span className="w-10 shrink-0 font-mono text-xs tabular-nums text-muted-foreground">
              {s.affinity}%
            </span>
            <Link
              to="/annunci"
              search={(prev) => ({ ...prev, annuncio: s.id })}
              className="min-w-0 truncate hover:underline"
            >
              {s.title}
              {s.company && (
                <span className="text-muted-foreground"> · {s.company}</span>
              )}
            </Link>
            {s.duplicate && (
              <Badge tone="warning" className="shrink-0">
                Possibile doppione
              </Badge>
            )}
          </li>
        ))}
      </ul>
      <p className="text-xs text-muted-foreground">
        Affinità calcolata sul tuo computer: nessun testo esce dal PC.
      </p>
    </section>
  )
}
