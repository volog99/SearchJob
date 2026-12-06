// Confronto affiancato di 2-3 annunci (spec otto funzioni §2.4): dati già presenti, gratis; la cifra migliore di ogni
// riga è evidenziata; «Chiedi all'AI quale conviene» mostra il costo prima e motivi legati alla tabella.
import { useMutation } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"

import { type CompareOut, JobsService, type JobWithMatch } from "@/client"
import Box from "@/components/Box/Box"
import AiCost from "@/components/Common/AiCost"
import { Button } from "@/components/ui/button"
import { formatDate } from "@/lib/dates"
import { errorText } from "@/lib/errorText"
import { annualSalary } from "@/lib/jobFilters"
import { cn } from "@/lib/utils"
import { voteFromScore } from "@/lib/vote"
import { moneyLabel } from "./JobRow"
import { TransitSources } from "./TransitSources"

type Row = {
  label: string
  value: (j: JobWithMatch) => string | null
  /** Per evidenziare la migliore: numero da confrontare e verso. */
  best?: { of: (j: JobWithMatch) => number | null; high: boolean }
}

const list = (v?: string[] | null) => (v?.length ? v.join(" · ") : null)
const posting = (j: JobWithMatch) =>
  (j.job.data ?? {}) as Record<string, unknown>
const text = (v: unknown) => (typeof v === "string" && v ? v : null)

const ROWS: Row[] = [
  { label: "Azienda", value: (j) => text(posting(j).company) },
  {
    label: "Luogo",
    value: (j) => text(posting(j).comune) ?? text(posting(j).location),
  },
  {
    label: "Tragitto",
    value: (j) =>
      j.commute_minutes != null ? `${j.commute_minutes} min` : null,
    best: { of: (j) => j.commute_minutes ?? null, high: false },
  },
  {
    label: "Stipendio",
    value: (j) => moneyLabel(j) ?? null,
    best: { of: (j) => annualSalary(posting(j)), high: true },
  },
  { label: "Contratto", value: (j) => text(posting(j).contract) },
  {
    label: "Voto",
    value: (j) => (j.match ? `${voteFromScore(j.match.score)}/10` : null),
    best: { of: (j) => j.match?.score ?? null, high: true },
  },
  {
    label: "Punteggio",
    value: (j) => (j.match ? String(j.match.score ?? 0) : null),
    best: { of: (j) => j.match?.score ?? null, high: true },
  },
  {
    label: "Affinità",
    value: (j) => (j.match ? String(j.match.ai_fit ?? 0) : null),
    best: { of: (j) => j.match?.ai_fit ?? null, high: true },
  },
  { label: "Punti forti", value: (j) => list(j.match?.pros) },
  { label: "Lacune", value: (j) => list(j.match?.gaps) },
  {
    label: "Scadenza",
    value: (j) => {
      const d = text(posting(j).expires_at)
      return d ? formatDate(d.slice(0, 10)) : null
    },
  },
  { label: "Stato", value: (j) => text(j.match?.status) },
]

function bestIndex(row: Row, jobs: JobWithMatch[]): number | null {
  if (!row.best) return null
  const values = jobs.map(row.best.of)
  const known = values.filter((v): v is number => v != null)
  if (known.length < 2) return null
  const target = row.best.high ? Math.max(...known) : Math.min(...known)
  return known.filter((v) => v === target).length === 1
    ? values.indexOf(target)
    : null
}

export default function CompareView({
  profileId,
  jobs,
}: {
  profileId: string
  jobs: JobWithMatch[]
}) {
  const ask = useMutation({
    mutationFn: () =>
      JobsService.compare({
        path: { profile_id: profileId },
        body: { job_ids: jobs.map((j) => j.job.id ?? "") },
      }).then((r) => r.data as CompareOut),
    meta: { errorToast: false },
  })
  const title = (id: string) =>
    text(posting(jobs.find((j) => j.job.id === id) ?? jobs[0]).title) ??
    "Annuncio"
  return (
    <div className="flex flex-col gap-4">
      <Box
        title="Voto e confronto"
        tint="f-sage"
        bodyClassName="overflow-x-auto"
      >
        <table className="w-full min-w-[640px] text-sm">
          <thead>
            <tr className="border-b bg-surface-2">
              <th className="sticky left-0 w-36 bg-surface-2 p-3 text-left font-medium">
                <span className="sr-only">Voce</span>
              </th>
              {jobs.map((j) => (
                <th key={j.job.id} scope="col" className="p-3 text-left">
                  <Link
                    to="/annunci"
                    search={{ annuncio: j.job.id }}
                    className="font-semibold underline-offset-2 hover:underline"
                  >
                    {text(posting(j).title) ?? "Annuncio"}
                  </Link>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ROWS.map((row) => {
              const best = bestIndex(row, jobs)
              return (
                <tr key={row.label} className="border-b last:border-0">
                  <th
                    scope="row"
                    className="sticky left-0 bg-card p-3 text-left font-medium text-muted-foreground"
                  >
                    {row.label}
                  </th>
                  {jobs.map((j, i) => (
                    <td
                      key={j.job.id}
                      className={cn(
                        "p-3 align-top",
                        best === i && "font-semibold text-primary",
                      )}
                      data-best={best === i ? "true" : undefined}
                    >
                      {row.value(j) ?? (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </td>
                  ))}
                </tr>
              )
            })}
          </tbody>
        </table>
      </Box>
      <TransitSources profileId={profileId} />
      <section className="flex flex-col gap-2 rounded-lg border p-4">
        <div className="flex flex-wrap items-center gap-3">
          <Button
            variant="secondary"
            disabled={ask.isPending}
            onClick={() => ask.mutate()}
          >
            {ask.isPending
              ? "Sto confrontando…"
              : "Chiedi all'AI quale conviene"}
          </Button>
          <AiCost aiRole="consigliere" />
        </div>
        {ask.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorText(ask.error)}
          </p>
        )}
        {ask.data && (
          <div className="flex flex-col gap-2 text-sm" data-testid="consiglio">
            <p>
              Conviene di più: <strong>{title(ask.data.scelta)}</strong>
            </p>
            <ul className="list-disc pl-5">
              {ask.data.motivi.map((m) => (
                <li key={`${m.job_id}-${m.campo}-${m.testo}`}>
                  <span className="text-muted-foreground">
                    {title(m.job_id)}:
                  </span>{" "}
                  {m.testo}
                </li>
              ))}
            </ul>
            <p className="text-xs text-muted-foreground">
              Motivi presi solo dai dati della tabella.
            </p>
          </div>
        )}
      </section>
    </div>
  )
}
