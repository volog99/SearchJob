// Scheda «Andamento» di Statistiche (spec funzioni prima del collaudo §2.9): conti fatti sul computer; l'AI,
// solo al clic, riscrive i consigli già decisi. Ogni riquadro senza dati dice perché.
import { useMutation, useQuery } from "@tanstack/react-query"
import type { ReactNode } from "react"

import { type GroupRate, InsightsService } from "@/client"
import { PageError, PageLoading } from "@/components/Common/PageState"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import { delta, STEP_LABELS, STOP_LABELS } from "./andamentoText"
import Proposals from "./Proposals"

const GROUPS: [string, string][] = [
  ["fonte", "Per fonte"],
  ["canale", "Per canale"],
  ["voto", "Per voto"],
  ["variante", "Per variante"],
]
const pct = (v: number) => `${Math.round(v * 100)}%`
const euro = (v: number) =>
  v.toLocaleString("it-IT", { style: "currency", currency: "EUR" })
const day = (v: string) => new Date(v).toLocaleDateString("it-IT")

function Box({
  title,
  reason,
  children,
}: {
  title: string
  reason?: string | null
  children?: ReactNode
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-1.5">
        {reason ? <p className="text-muted-foreground">{reason}</p> : children}
      </CardContent>
    </Card>
  )
}

function Rates({ rows }: { rows: GroupRate[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left tabular-nums">
        <thead className="text-muted-foreground">
          <tr>
            <th className="py-1 font-normal">Gruppo</th>
            <th className="font-normal">Inviate</th>
            <th className="font-normal">Risposte</th>
            <th className="font-normal">Colloqui</th>
            <th className="font-normal">Giorni (mediana)</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.key} className="border-t">
              <td className="py-1">{r.key}</td>
              <td>{r.n}</td>
              <td>{pct(r.any_rate)}</td>
              <td>{pct(r.interview_rate)}</td>
              <td>{r.median_days ?? "dati insufficienti"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function AndamentoView({ profileId }: { profileId: string }) {
  const { showErrorToast } = useCustomToast()
  const data = useQuery({
    queryKey: [K.andamento, profileId],
    queryFn: () =>
      InsightsService.andamento({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(profileId),
  })
  const rewrite = useMutation({
    mutationFn: () =>
      InsightsService.andamentoText({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    onError: handleError.bind(showErrorToast),
  })
  if (data.isPending) return <PageLoading />
  if (data.isError || !data.data)
    return (
      <PageError
        what="l'andamento"
        error={data.error}
        onRetry={() => data.refetch()}
      />
    )
  const { report, compare, consigli } = data.data
  const { auto, capo_minutes, ai_cost, pay, skills, concorsi, funnel } = report
  const advice = rewrite.data?.consigli ?? consigli
  const max = Math.max(1, ...funnel.steps.map((s) => s.count))

  return (
    <div className="flex flex-col gap-4" data-testid="andamento">
      <Box title="Ultimi 14 giorni" reason={compare.reason}>
        <ul className="grid gap-2 sm:grid-cols-5">
          {compare.rows.map((r) => (
            <li key={r.key}>
              <p className="text-muted-foreground">{STEP_LABELS[r.key]}</p>
              <p className="text-xl tabular-nums">{r.current}</p>
              <p className="text-foreground-secondary">
                {delta(r.current, r.previous)}
              </p>
            </li>
          ))}
        </ul>
        <p className="text-muted-foreground">
          Risposte e colloqui: entro 14 giorni dall'invio, sulle candidature
          inviate 14–28 giorni fa ({compare.cohort_current}) contro 28–42 (
          {compare.cohort_previous}).
        </p>
      </Box>

      <Box title="Consigli">
        {advice.length ? (
          <ul className="list-disc space-y-1 pl-5" data-testid="consigli">
            {advice.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        ) : (
          <p className="text-muted-foreground">
            Dati insufficienti per un consiglio: servono candidature inviate.
          </p>
        )}
        {advice.length > 0 && (
          <Button
            variant="outline"
            size="sm"
            disabled={rewrite.isPending}
            onClick={() => rewrite.mutate()}
          >
            Riscrivi con l'AI
          </Button>
        )}
        {rewrite.data && !rewrite.data.da_ai && (
          <p className="text-muted-foreground">
            AI non disponibile: resta il testo di SearchJob.
          </p>
        )}
      </Box>
      <Proposals profileId={profileId} />

      <Box title="Imbuto degli ultimi 90 giorni" reason={funnel.reason}>
        <ul className="space-y-1">
          {funnel.steps.map((s) => (
            <li key={s.key} className="flex items-center gap-2">
              <span className="w-40 shrink-0">{STEP_LABELS[s.key]}</span>
              <span className="bg-muted h-3 flex-1 rounded">
                <span
                  className="bg-primary block h-3 rounded"
                  style={{ width: `${(s.count / max) * 100}%` }}
                />
              </span>
              <span className="w-24 text-right tabular-nums">
                {s.count}
                {s.conversion != null && ` (${pct(s.conversion)})`}
              </span>
            </li>
          ))}
        </ul>
        <p className="text-muted-foreground">{funnel.note}</p>
      </Box>

      {GROUPS.map(([by, title]) => (
        <Box
          key={by}
          title={title}
          reason={
            report.groups[by]?.length
              ? null
              : "Dati insufficienti: nessuna candidatura conclusa."
          }
        >
          <Rates rows={report.groups[by] ?? []} />
        </Box>
      ))}

      <Box title="Da solo" reason={auto.reason}>
        <p>
          Partite da sole: {auto.da_solo} · inviate da te: {auto.capo} · non
          noto: {auto.non_noto}
        </p>
        {Boolean(auto.non_noto) && (
          <p className="text-muted-foreground">
            «Non noto»: inviate prima che SearchJob registrasse chi invia.
          </p>
        )}
        {Object.entries(auto.stops ?? {}).map(([code, n]) => (
          <p key={code}>
            Ferme: {STOP_LABELS[code] ?? STOP_LABELS.altro} ({n})
          </p>
        ))}
        <p className="text-muted-foreground">
          {capo_minutes.average != null
            ? `Minuti tuoi per candidatura: ${capo_minutes.average} (minuti nell'app, stima per difetto).`
            : capo_minutes.reason}
        </p>
      </Box>

      <Box title="Costo AI per settimana" reason={ai_cost.reason}>
        {ai_cost.weeks?.map((w) => (
          <p key={w.week} className="tabular-nums">
            Settimana del {day(w.week)}: {euro(w.eur)}
          </p>
        ))}
        {ai_cost.per_sent != null && (
          <p>Per candidatura inviata: {euro(ai_cost.per_sent)}</p>
        )}
        {Boolean(ai_cost.unassigned_eur) && (
          <p className="text-muted-foreground">
            Senza profilo, in tutta l'installazione:{" "}
            {euro(ai_cost.unassigned_eur ?? 0)}
          </p>
        )}
      </Box>

      <Box title="Stipendio offerto e riferimento" reason={pay.reason}>
        {pay.items?.map((p) => (
          <p key={p.application_id}>
            Offerti {euro(p.ral)} ·{" "}
            {p.reference
              ? `riferimento Eurostat ${p.reference.year}, ${p.reference.label}: ${euro(p.reference.gross_year)}`
              : p.message}
          </p>
        ))}
      </Box>

      <Box title="Competenze che mancano" reason={skills.reason}>
        {skills.items?.map((s) => (
          <div key={s.label}>
            <p>
              {s.label} ({s.count} annunci)
            </p>
            {s.courses?.map((c) => (
              <a
                key={c.url}
                href={c.url}
                target="_blank"
                rel="noreferrer"
                className="text-foreground-secondary block pl-3 underline underline-offset-4"
              >
                {c.title}
              </a>
            ))}
          </div>
        ))}
      </Box>

      <Box title="Concorsi compatibili" reason={concorsi.reason}>
        {concorsi.items?.map((c) => (
          <p key={c.title}>
            {c.title}
            {c.deadline && ` · domande entro il ${day(c.deadline)}`}
          </p>
        ))}
      </Box>
    </div>
  )
}
