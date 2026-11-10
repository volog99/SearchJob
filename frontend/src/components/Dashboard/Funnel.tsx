import { Link } from "@tanstack/react-router"

import type { Funnel as FunnelData } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

/** Imbuto: inviate → risposte → colloqui → offerte, con i tassi (barre orizzontali). */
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
          to="/risultati"
          className="text-sm text-primary underline touch:inline-block touch:py-2.5"
        >
          Risultati
        </Link>
      </CardHeader>
      <CardContent
        className="flex flex-col gap-2 text-sm tabular-nums"
        data-testid="imbuto-dashboard"
      >
        {steps.map(([label, n], i) => (
          <div key={label} className="flex items-center gap-2">
            <span className="w-20">{label}</span>
            <div className="h-3 flex-1 rounded-full bg-muted">
              <div
                className="h-3 rounded-full bg-primary"
                style={{ width: `${(n / max) * 100}%` }}
              />
            </div>
            <span className="w-24 text-right">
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
