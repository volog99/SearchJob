import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useState } from "react"

import { type InsightGroupRate, InsightsService } from "@/client"
import ApplicationsTabs from "@/components/Applications/ApplicationsTabs"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import { groupsNote } from "@/components/Insights/groupsNote"
import Proposals from "@/components/Insights/Proposals"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useActiveProfile from "@/hooks/useActiveProfile"

export const Route = createFileRoute("/_layout/risultati")({
  component: Risultati,
  head: () => ({ meta: [{ title: "Risultati - SearchJob" }] }),
})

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

function Risultati() {
  const { active, isLoading, isError } = useActiveProfile()
  const [by, setBy] = useState("fonte")
  const [sort, setSort] = useState<SortKey>("positive_rate")
  const id = active?.id ?? ""
  const data = useQuery({
    queryKey: ["insights", id, by],
    queryFn: () =>
      InsightsService.insights({
        path: { profile_id: id },
        query: { by: by as never },
      }).then((r) => r.data),
    enabled: Boolean(id),
  })
  if (isLoading || data.isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="I risultati mostrano cosa funziona nelle tue candidature: fonti, canali e tassi di risposta."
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
  const { funnel, groups, experiments } = data.data
  // «Inviate» conta tutte; i gruppi solo quelle già valutabili: lo si dice
  const note = groupsNote(funnel.inviate, groups)
  const rows = [...groups].sort(
    (a, b) => (b[sort] as number) - (a[sort] as number),
  )
  const head = (key: SortKey, label: string) => (
    <th className="p-1 text-left">
      <button
        type="button"
        className="underline touch:py-2.5"
        onClick={() => setSort(key)}
      >
        {label}
      </button>
    </th>
  )
  return (
    <div className="flex flex-col gap-6">
      <ApplicationsTabs />
      <div>
        <h1 className="text-2xl font-bold">Risultati</h1>
        <p className="text-muted-foreground">
          Cosa funziona nelle tue candidature, calcolato sul tuo computer senza
          AI.
        </p>
      </div>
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
            className="grid grid-cols-2 gap-3 sm:grid-cols-5 tabular-nums"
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
              <Card key={label}>
                <CardContent className="p-4">
                  <div className="text-sm text-muted-foreground">{label}</div>
                  <div className="text-3xl font-semibold">{n}</div>
                </CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
              <CardTitle>Per gruppo</CardTitle>
              <select
                aria-label="Raggruppa per"
                className="rounded-md border px-2 py-1 text-sm"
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
                <thead>
                  <tr>
                    <th className="p-1 text-left">Gruppo</th>
                    {head("n", "Candidature")}
                    {head("any_rate", "Risposte")}
                    {head("positive_rate", "Positive")}
                    {head("interview_rate", "Colloqui")}
                    <th className="p-1 text-left">Tempo medio</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r: InsightGroupRate) => (
                    <tr key={r.key} className="border-t">
                      <td className="p-1">{r.key}</td>
                      <td className="p-1">{r.n}</td>
                      {r.sufficient ? (
                        <>
                          <td className="p-1">{pct(r.any_rate)}</td>
                          <td className="p-1">{pct(r.positive_rate)}</td>
                          <td className="p-1">{pct(r.interview_rate)}</td>
                        </>
                      ) : (
                        <td className="p-1 text-muted-foreground" colSpan={3}>
                          dati ancora insufficienti
                        </td>
                      )}
                      <td className="p-1">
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
      <Proposals profileId={id} />
    </div>
  )
}
