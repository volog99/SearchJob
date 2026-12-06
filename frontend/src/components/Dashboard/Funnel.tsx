import { Link } from "@tanstack/react-router"

import type { Funnel as FunnelData } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

/** Imbuto: inviate → risposte → colloqui → offerte; barre che si riempiono, conteggi a destra in mono. */
export default function Funnel({ funnel }: { funnel: FunnelData }) {
  const steps: [string, number][] = [
    ["Inviate", funnel.inviate],
    ["Risposte", funnel.risposte],
    ["Colloqui", funnel.colloqui],
    ["Offerte", funnel.offerte],
  ]
  const max = Math.max(1, funnel.inviate)
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle>Imbuto</CardTitle>
        <Link
          to="/statistiche"
          className="text-sm text-foreground-secondary underline underline-offset-4 touch:inline-block touch:py-2.5"
        >
          Risultati
        </Link>
      </CardHeader>
      <CardContent
        className="flex flex-col gap-3 text-sm"
        data-testid="imbuto-dashboard"
      >
        {steps.map(([label, n], i) => (
          <div key={label} className="flex items-center gap-3">
            <span className="w-20 text-foreground-secondary">{label}</span>
            <div className="h-2 flex-1 overflow-hidden rounded-[4px] bg-surface-3">
              <div
                className="h-2 rounded-[4px] bg-primary animate-bar-fill"
                style={{ width: `${(n / max) * 100}%` }}
              />
            </div>
            <span className="w-24 text-right font-mono text-xs tabular-nums">
              {n}
              {i > 0 && funnel.inviate > 0
                ? ` (${Math.round((n / funnel.inviate) * 100)}%)`
                : ""}
            </span>
          </div>
        ))}
      </CardContent>
    </Card>
  )
}
