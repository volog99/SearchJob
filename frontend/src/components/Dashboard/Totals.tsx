import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react"
import type { ReactNode } from "react"

import type { Totals as TotalsData } from "@/client"
import CountUp from "@/components/Common/CountUp"
import { DEFAULT_VOTE_THRESHOLD } from "@/lib/vote"

/** Variazione rispetto al periodo precedente: freccia e colore, testo invariato per chi legge. */
function Change({ value }: { value?: number | null }) {
  if (value == null) return null
  const Icon = value > 0 ? ArrowUpRight : value < 0 ? ArrowDownRight : Minus
  const tone =
    value > 0
      ? "text-success"
      : value < 0
        ? "text-destructive"
        : "text-muted-foreground"
  const sign = value > 0 ? "+" : ""
  return (
    <span className={`flex items-center gap-1 text-xs tabular-nums ${tone}`}>
      <Icon className="size-3.5 shrink-0" aria-hidden="true" />
      <span>
        {sign}
        {value}
        <span className="max-sm:sr-only"> rispetto al periodo precedente</span>
      </span>
    </span>
  )
}

/** Mini-barre degli ultimi giorni (prototipo `.f-spark`): 6 px di larghezza, 30 di altezza, l'ultima in risalto. */
export function Spark({ values, label }: { values: number[]; label: string }) {
  if (values.length < 2) return null
  const top = Math.max(1, ...values)
  return (
    <span
      role="img"
      aria-label={`${label}: ${values.join(", ")}`}
      data-testid="mini-barre"
      className="flex h-[30px] items-end gap-[3px]"
    >
      {values.map((v, i) => (
        <i
          // biome-ignore lint/suspicious/noArrayIndexKey: barre fisse, una per giorno
          key={i}
          style={{ height: Math.max(2, Math.round((v / top) * 30)) }}
          className={`w-1.5 rounded-t-sm rounded-b-[1px] ${i === values.length - 1 ? "bg-foreground" : "bg-[var(--line2)]"}`}
        />
      ))}
    </span>
  )
}

/** Numeri in cima, in una sola fascia (prototipo): annunci, quelli con il voto da avviso, candidature inviate. */
export default function Totals({
  totals,
  thresholdVote = DEFAULT_VOTE_THRESHOLD,
  extra,
  days = [],
}: {
  totals: TotalsData
  thresholdVote?: number
  /** Quarta cella (R9, F54): la spesa AI del mese; senza, la fascia resta a tre numeri. */
  extra?: ReactNode
  /** Andamento giorno per giorno (stesso periodo del Pannello): ne escono le mini-barre. */
  days?: { jobs: number; pertinent: number; applications: number }[]
}) {
  const last = days.slice(-7)
  const cards: [string, TotalsData["jobs"], number[]][] = [
    ["Annunci rilevati", totals.jobs, last.map((d) => d.jobs)],
    [
      `Annunci con voto ${thresholdVote} o più`,
      totals.pertinent,
      last.map((d) => d.pertinent),
    ],
    [
      "Candidature inviate",
      totals.applications,
      last.map((d) => d.applications),
    ],
  ]
  return (
    <div
      className={`bg-card grid grid-cols-1 divide-y overflow-hidden rounded-[10px] border sm:divide-x sm:divide-y-0 ${extra ? "sm:grid-cols-4" : "sm:grid-cols-3"}`}
      data-testid="totali"
    >
      {cards.map(([label, t, spark], i) => (
        <div
          key={label}
          className="animate-list-in flex flex-col justify-between gap-0.5 px-4 py-2 sm:min-h-24 sm:gap-1 sm:px-5 sm:py-4"
          style={{ "--i": i } as React.CSSProperties}
        >
          <span className="text-sm font-medium text-muted-foreground">
            {label}
          </span>
          <div className="flex items-end justify-between gap-3">
            <CountUp
              value={t.value}
              className="font-mono text-[22px] leading-7 font-semibold sm:text-[32px] sm:leading-9"
            />
            <Spark values={spark} label="Ultimi 7 giorni" />
          </div>
          <Change value={t.change} />
        </div>
      ))}
      {extra}
    </div>
  )
}
