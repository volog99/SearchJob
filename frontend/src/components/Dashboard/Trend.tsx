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
const PAD = 8 // margine nel riquadro: il primo e l'ultimo punto non toccano il bordo
const MIN_DAYS = 7 // con pochi dati la linea non si schiaccia su un solo giorno
const DOTS_UP_TO = 31 // oltre, i punti si sovrappongono: restano solo le linee

/** Coordinate di un punto nel riquadro W×H con margine; con un solo giorno sta a sinistra, con tutti zero in basso. */
export function trendPoint(i: number, n: number, v: number, max: number) {
  const step = n > 1 ? (W - 2 * PAD) / (n - 1) : 0
  return {
    x: Math.round(PAD + i * step),
    y: Math.round(H - PAD - (v / max) * (H - 2 * PAD)),
  }
}

/** Punti di una serie nel riquadro. */
export function trendPoints(values: number[], max: number): string {
  return values
    .map((v, i) => {
      const p = trendPoint(i, values.length, v, max)
      return `${p.x},${p.y}`
    })
    .join(" ")
}

/** Toglie i giorni vuoti all'inizio (ne restano almeno MIN_DAYS): con pochi dati il grafico non è un picco isolato. */
export function visibleDays(days: TrendDay[]): TrendDay[] {
  const first = days.findIndex((d) => SERIES.some((s) => d[s.key] > 0))
  if (first <= 0) return days
  return days.slice(Math.min(first, Math.max(0, days.length - MIN_DAYS)))
}

/** Andamento giornaliero di annunci rilevati, pertinenti e candidature. */
export default function Trend({ days: all }: { days: TrendDay[] }) {
  const days = visibleDays(all)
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
                {[PAD, H / 2, H - PAD].map((y) => (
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
                {days.length <= DOTS_UP_TO &&
                  SERIES.map((s) =>
                    days.map((d, i) => {
                      const p = trendPoint(i, days.length, d[s.key], max)
                      return (
                        <line
                          key={`${s.key}-${String(d.day)}`}
                          x1={p.x}
                          x2={p.x}
                          y1={p.y}
                          y2={p.y}
                          stroke={s.color}
                          strokeWidth={6}
                          strokeLinecap="round" // punto tondo che non si deforma con il riquadro
                          vectorEffect="non-scaling-stroke"
                        />
                      )
                    }),
                  )}
                {days.map((d, i) => (
                  <rect
                    key={String(d.day)}
                    x={
                      PAD +
                      (i - 0.5) * ((W - 2 * PAD) / Math.max(1, days.length - 1))
                    }
                    width={(W - 2 * PAD) / Math.max(1, days.length - 1)}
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
