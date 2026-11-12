// Andamento giornaliero in SVG semplice (T4, P2): tre linee, griglia, legenda e un riquadro per giorno con il
// dettaglio al passaggio del mouse. Sostituisce recharts (≈390 kB) che serviva solo qui.
import type { TrendDay } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { formatDayMonth } from "@/lib/dates"

const SERIES = [
  { key: "jobs", label: "Annunci rilevati", color: "var(--chart-2)" },
  { key: "pertinent", label: "Pertinenti", color: "var(--chart-1)" },
  {
    key: "applications",
    label: "Candidature",
    color: "var(--chart-3)",
    dash: "4 3",
  },
] as const

const W = 600
const H = 200

/** Punti di una serie nel riquadro W×H; con un solo giorno la linea è piatta, con tutti zero sta in basso. */
export function trendPoints(values: number[], max: number): string {
  const step = values.length > 1 ? W / (values.length - 1) : 0
  return values
    .map((v, i) => `${Math.round(i * step)},${Math.round(H - (v / max) * H)}`)
    .join(" ")
}

/** Andamento giornaliero di annunci rilevati, pertinenti e candidature. */
export default function Trend({ days }: { days: TrendDay[] }) {
  const max = Math.max(1, ...days.flatMap((d) => SERIES.map((s) => d[s.key])))
  const labels = days.map((d) => formatDayMonth(String(d.day)))
  const last = days[days.length - 1]
  return (
    <Card>
      <CardHeader>
        <CardTitle>Andamento</CardTitle>
      </CardHeader>
      <CardContent data-testid="andamento">
        {days.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            Nessun dato nel periodo.
          </p>
        ) : (
          <>
            <div className="flex h-56 gap-2">
              <div className="flex w-7 flex-col justify-between text-right text-xs text-muted-foreground tabular-nums">
                <span>{max}</span>
                <span>{Math.round(max / 2)}</span>
                <span>0</span>
              </div>
              <svg
                role="img"
                aria-label={
                  last
                    ? `Andamento: ultimo giorno ${last.jobs} annunci, ${last.pertinent} pertinenti, ${last.applications} candidature`
                    : "Andamento"
                }
                viewBox={`0 0 ${W} ${H}`}
                preserveAspectRatio="none"
                className="h-full w-full min-w-0 flex-1 overflow-visible" // senza min-w-0 la larghezza naturale (600) allarga la pagina sul telefono
              >
                {[0, H / 2, H].map((y) => (
                  <line
                    key={y}
                    x1={0}
                    x2={W}
                    y1={y}
                    y2={y}
                    stroke="var(--border)"
                    vectorEffect="non-scaling-stroke"
                  />
                ))}
                {SERIES.map((s) => (
                  <polyline
                    key={s.key}
                    points={trendPoints(
                      days.map((d) => d[s.key]),
                      max,
                    )}
                    fill="none"
                    stroke={s.color}
                    strokeWidth={2}
                    strokeDasharray={"dash" in s ? s.dash : undefined}
                    vectorEffect="non-scaling-stroke"
                  />
                ))}
                {days.map((d, i) => (
                  <rect
                    key={String(d.day)}
                    x={(i - 0.5) * (W / Math.max(1, days.length - 1))}
                    width={W / Math.max(1, days.length - 1)}
                    y={0}
                    height={H}
                    fill="transparent"
                  >
                    <title>
                      {`${labels[i]}: ${d.jobs} annunci, ${d.pertinent} pertinenti, ${d.applications} candidature`}
                    </title>
                  </rect>
                ))}
              </svg>
            </div>
            <div className="mt-1 flex justify-between pl-9 text-xs text-muted-foreground">
              <span>{labels[0]}</span>
              {days.length > 2 && (
                <span>{labels[Math.floor(days.length / 2)]}</span>
              )}
              {days.length > 1 && <span>{labels[labels.length - 1]}</span>}
            </div>
            <ul className="mt-3 flex flex-wrap justify-center gap-4 text-xs">
              {SERIES.map((s) => (
                <li key={s.key} className="flex items-center gap-1.5">
                  <span
                    aria-hidden
                    className="inline-block h-0.5 w-4"
                    style={{ background: s.color }}
                  />
                  {s.label}
                </li>
              ))}
            </ul>
          </>
        )}
      </CardContent>
    </Card>
  )
}
