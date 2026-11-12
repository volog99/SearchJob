import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react"

import type { Totals as TotalsData } from "@/client"
import CountUp from "@/components/Common/CountUp"
import { Card, CardContent } from "@/components/ui/card"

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

/** Tre riquadri compatti da 96 px (grafica §6): etichetta, numero che conta, variazione. */
export default function Totals({ totals }: { totals: TotalsData }) {
  const cards: [string, TotalsData["jobs"]][] = [
    ["Annunci rilevati", totals.jobs],
    ["Annunci pertinenti", totals.pertinent],
    ["Candidature inviate", totals.applications],
  ]
  return (
    <div className="grid grid-cols-3 gap-2 sm:gap-3" data-testid="totali">
      {cards.map(([label, t], i) => (
        <Card
          key={label}
          className="animate-list-in max-sm:gap-0 max-sm:py-0"
          style={{ "--i": i } as React.CSSProperties}
        >
          <CardContent className="flex flex-col justify-between gap-0.5 px-3 py-2 sm:min-h-24 sm:gap-1 sm:px-5 sm:py-4">
            <span className="text-xs font-medium text-muted-foreground">
              {label}
            </span>
            <CountUp
              value={t.value}
              className="font-mono text-[22px] font-semibold leading-7 sm:text-[32px] sm:leading-9"
            />
            <Change value={t.change} />
          </CardContent>
        </Card>
      ))}
    </div>
  )
}
