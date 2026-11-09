import { Link } from "@tanstack/react-router"

import type { TopJob } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

/** I 5 annunci proposti con il punteggio più alto non ancora usati, con «Candidatura veloce» in Annunci. */
export default function TopJobs({ jobs }: { jobs: TopJob[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Migliori annunci nuovi</CardTitle>
      </CardHeader>
      <CardContent className="text-sm" data-testid="migliori-annunci">
        {jobs.length === 0 ? (
          <p className="text-muted-foreground">
            Nessun annuncio nuovo sopra soglia.{" "}
            <Link to="/annunci" className="underline">
              Avvia la ricerca
            </Link>
          </p>
        ) : (
          <ul className="flex flex-col gap-2">
            {jobs.map((j) => (
              <li
                key={String(j.job_id)}
                className="flex items-center justify-between gap-2"
              >
                <span>
                  <span className="font-medium">{j.title ?? "Annuncio"}</span>
                  {j.company && (
                    <span className="text-muted-foreground">
                      {" "}
                      · {j.company}
                    </span>
                  )}
                </span>
                <span className="flex items-center gap-2 tabular-nums">
                  {j.score}
                  <Link to="/annunci" className="text-primary underline">
                    Candidatura veloce
                  </Link>
                </span>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
