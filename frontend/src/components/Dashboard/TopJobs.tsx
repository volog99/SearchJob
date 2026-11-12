import { Link } from "@tanstack/react-router"

import type { SavedSearchOut, TopJob } from "@/client"
import { newLabel } from "@/components/Jobs/SavedSearchTabs"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

/** I migliori annunci nuovi: punteggio in mono, titolo e azienda, «Candidatura veloce» in Annunci. */
export default function TopJobs({
  jobs,
  saved = [],
}: {
  jobs: TopJob[]
  saved?: SavedSearchOut[]
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Migliori annunci nuovi</CardTitle>
      </CardHeader>
      <CardContent className="text-sm" data-testid="migliori-annunci">
        {jobs.length === 0 ? (
          <p className="text-muted-foreground">
            Nessun annuncio nuovo sopra soglia.{" "}
            <Link to="/annunci" className="text-foreground underline">
              Avvia la ricerca
            </Link>
          </p>
        ) : (
          <ul className="flex flex-col divide-y">
            {jobs.map((j) => (
              <li
                key={String(j.job_id)}
                className="flex items-center gap-3 py-2 first:pt-0 last:pb-0"
              >
                <span className="flex size-9 shrink-0 items-center justify-center rounded-md bg-primary-soft font-mono text-xs font-medium text-primary tabular-nums">
                  {j.score}
                </span>
                <span className="flex min-w-0 flex-1 flex-col">
                  <span className="truncate font-medium">
                    {j.title ?? "Annuncio"}
                  </span>
                  {j.company && (
                    <span className="truncate text-xs text-muted-foreground">
                      {j.company}
                    </span>
                  )}
                </span>
                <Link
                  to="/annunci"
                  className="shrink-0 text-xs text-foreground-secondary underline underline-offset-4 touch:py-2.5"
                >
                  Candidatura veloce
                </Link>
              </li>
            ))}
          </ul>
        )}
        {saved.length > 0 && (
          <div
            className="mt-3 flex flex-wrap gap-2 border-t pt-3"
            data-testid="ricerche-salvate-pannello"
          >
            {saved.slice(0, 3).map((s) => (
              <Link
                key={s.id}
                to="/annunci"
                search={s.filters as never}
                className="rounded-full border px-3 py-1 text-xs hover:bg-muted"
              >
                {s.name}
                {(s.new_count ?? 0) > 0 && ` · ${newLabel(s.new_count ?? 0)}`}
              </Link>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
