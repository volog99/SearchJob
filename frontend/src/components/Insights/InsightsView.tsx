// Vista «Risultati» delle Candidature (grafica 2026-11-10 §6): imbuto come tessere compatte, tassi per gruppo,
// esperimenti e proposte. Calcolato sul computer dell'utente, senza AI.
import { useQuery } from "@tanstack/react-query"
import { useState } from "react"

import { type InsightGroupRate, InsightsService } from "@/client"
import CountUp from "@/components/Common/CountUp"
import { PageError, PageLoading } from "@/components/Common/PageState"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { K } from "@/lib/queryKeys"
import { cn } from "@/lib/utils"
import { DEFAULT_VOTE_THRESHOLD } from "@/lib/vote"
import { groupsNote } from "./groupsNote"
import Proposals from "./Proposals"
import VoteDistribution from "./VoteDistribution"

const GROUPS: [string, string][] = [
  ["fonte", "Fonte"],
  ["canale", "Canale"],
  ["punteggio", "Punteggio"],
  ["tipo", "Tipo"],
  ["eta_annuncio", "Età dell'annuncio"],
  ["giorno", "Giorno"],
  ["fascia_oraria", "Fascia oraria"],
  ["distanza", "Distanza"],
  ["contratto", "Contratto"],
  ["variante", "Variante"],
]
const VERDICT: Record<string, string> = {
  insufficient: "dati ancora insufficienti",
  running: "in corso",
  no_difference: "nessuna differenza",
  "winner:A": "vince A",
  "winner:B": "vince B",
}
type SortKey = "n" | "any_rate" | "positive_rate" | "interview_rate"
const pct = (v: number) => `${Math.round(v * 100)}%`

export default function InsightsView({
  profileId,
  thresholdVote = DEFAULT_VOTE_THRESHOLD,
  intro = true,
}: {
  profileId: string
  /** Voto da cui scatta l'avviso (segna le barre dei voti). */
  thresholdVote?: number
  /** La frase sotto il titolo: la pagina Statistiche l'ha già nella testata. */
  intro?: boolean
}) {
  const [by, setBy] = useState("fonte")
  const [sort, setSort] = useState<SortKey>("positive_rate")
  const data = useQuery({
    queryKey: [K.insights, profileId, by],
    queryFn: () =>
      InsightsService.insights({
        path: { profile_id: profileId },
        query: { by: by as never },
      }).then((r) => r.data),
    enabled: Boolean(profileId),
  })
  if (data.isPending) return <PageLoading />
  if (data.isError)
    return (
      <PageError
        what="i risultati"
        error={data.error}
        onRetry={() => data.refetch()}
      />
    )
  if (!data.data)
    return (
      <p
        className="text-muted-foreground"
        data-testid="risultati-non-disponibili"
      >
        I risultati non sono disponibili in questo momento: riprova tra poco.
      </p>
    )
  const { funnel, groups, experiments, vote_distribution } = data.data
  // «Inviate» conta tutte; i gruppi solo quelle già valutabili: lo si dice
  const note = groupsNote(funnel.inviate, groups)
  const rows = [...groups].sort(
    (a, b) => (b[sort] as number) - (a[sort] as number),
  )
  const head = (key: SortKey, label: string) => (
    <th className="p-2 text-left text-xs font-medium tracking-wide text-muted-foreground uppercase">
      <button
        type="button"
        aria-pressed={sort === key}
        className={cn(
          "underline-offset-4 hover:underline touch:py-2.5",
          sort === key && "text-foreground underline",
        )}
        onClick={() => setSort(key)}
      >
        {label}
      </button>
    </th>
  )
  return (
    <div className="flex flex-col gap-5" data-testid="vista-risultati">
      {intro && (
        <p className="text-[13px] text-muted-foreground">
          Cosa funziona nelle tue candidature, calcolato sul tuo computer senza
          AI.
        </p>
      )}
      <VoteDistribution
        counts={vote_distribution}
        thresholdVote={thresholdVote}
      />
      {funnel.inviate === 0 ? (
        <Card data-testid="risultati-vuoti">
          <CardContent className="p-5 text-sm">
            Ancora nessuna candidatura inviata. Quando invierai le prime
            candidature qui vedrai l'imbuto, i tassi di risposta per fonte,
            canale e punteggio, gli esperimenti in corso e le proposte per
            migliorare.
          </CardContent>
        </Card>
      ) : (
        <>
          <div
            className="grid grid-cols-2 gap-3 sm:grid-cols-5"
            data-testid="imbuto"
          >
            {(
              [
                ["Inviate", funnel.inviate],
                ["Risposte", funnel.risposte],
                ["Positive", funnel.positive],
                ["Colloqui", funnel.colloqui],
                ["Offerte", funnel.offerte],
              ] as [string, number][]
            ).map(([label, n]) => (
              <div
                key={label}
                className="rounded-[10px] border bg-card px-4 py-3"
              >
                <div className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
                  {label}
                </div>
                <CountUp
                  value={n}
                  className="font-mono text-2xl font-semibold leading-8"
                />
              </div>
            ))}
          </div>
          <Card>
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
              <CardTitle>Per gruppo</CardTitle>
              <select
                aria-label="Raggruppa per"
                className="h-9 rounded-[6px] border bg-background px-2 text-sm"
                value={by}
                onChange={(e) => setBy(e.target.value)}
              >
                {GROUPS.map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              {note && (
                <p
                  className="mb-2 text-sm text-muted-foreground"
                  data-testid="nota-gruppi"
                >
                  {note}
                </p>
              )}
              <table
                className="w-full text-sm tabular-nums"
                data-testid="tabella-gruppi"
              >
                <thead className="bg-surface-2">
                  <tr>
                    <th className="p-2 text-left text-xs font-medium tracking-wide text-muted-foreground uppercase">
                      Gruppo
                    </th>
                    {head("n", "Candidature")}
                    {head("any_rate", "Risposte")}
                    {head("positive_rate", "Positive")}
                    {head("interview_rate", "Colloqui")}
                    <th className="p-2 text-left text-xs font-medium tracking-wide text-muted-foreground uppercase">
                      Tempo medio
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r: InsightGroupRate) => (
                    <tr key={r.key} className="h-11 border-t">
                      <td className="p-2">{r.key}</td>
                      <td className="p-2 font-mono">{r.n}</td>
                      {r.sufficient ? (
                        <>
                          <td className="p-2 font-mono">{pct(r.any_rate)}</td>
                          <td className="p-2 font-mono">
                            {pct(r.positive_rate)}
                          </td>
                          <td className="p-2 font-mono">
                            {pct(r.interview_rate)}
                          </td>
                        </>
                      ) : (
                        <td className="p-2 text-muted-foreground" colSpan={3}>
                          dati ancora insufficienti
                        </td>
                      )}
                      <td className="p-2 font-mono">
                        {r.avg_reply_days != null
                          ? `${r.avg_reply_days} giorni`
                          : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        </>
      )}
      {experiments.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Esperimenti</CardTitle>
          </CardHeader>
          <CardContent
            className="flex flex-col gap-2 text-sm"
            data-testid="esperimenti"
          >
            {experiments.map((e) => (
              <div key={e.key}>
                <span className="font-medium">{e.nome}</span>{" "}
                <span className="text-muted-foreground">
                  {e.status === "done"
                    ? (VERDICT[e.result ?? ""] ?? e.result)
                    : (VERDICT[e.verdict] ?? e.verdict)}
                </span>
                <div className="tabular-nums">
                  A · {String(e.a.label)}: {String(e.a.positive)} positive su{" "}
                  {String(e.a.n)} · B · {String(e.b.label)}:{" "}
                  {String(e.b.positive)} positive su {String(e.b.n)}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
      <Proposals profileId={profileId} />
    </div>
  )
}
