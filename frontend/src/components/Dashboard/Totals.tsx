import type { Totals as TotalsData } from "@/client"
import { Card, CardContent } from "@/components/ui/card"

function Change({ value }: { value?: number | null }) {
  if (value == null) return null
  const sign = value > 0 ? "+" : ""
  return (
    <span className="text-sm text-muted-foreground tabular-nums">
      {sign}
      {value} rispetto al periodo precedente
    </span>
  )
}

/** Tre schede: annunci rilevati, pertinenti, candidature inviate (spec Dashboard §3.1). */
export default function Totals({ totals }: { totals: TotalsData }) {
  const cards: [string, TotalsData["jobs"]][] = [
    ["Annunci rilevati", totals.jobs],
    ["Annunci pertinenti", totals.pertinent],
    ["Candidature inviate", totals.applications],
  ]
  return (
    <div className="grid gap-3 sm:grid-cols-3" data-testid="totali">
      {cards.map(([label, t]) => (
        <Card key={label}>
          <CardContent className="flex flex-col gap-1 p-5">
            <span className="text-sm text-muted-foreground">{label}</span>
            <span className="text-[40px] font-semibold leading-none tabular-nums">
              {t.value}
            </span>
            <Change value={t.change} />
          </CardContent>
        </Card>
      ))}
    </div>
  )
}
