// Quadrante del voto da 1 a 10 (spec ridisegno §3.2): 10 tacche e la lancetta.
// Tacche accese: 1-4 --txd, 5-6 --tx2, 7-10 --tx; la lancetta è l'unico arancio (--acc); il 10 ha il doppio anello.
// Adattato da docs/design/prototipo/index.src.html (`dial`). Misure: riga 20 px, dettaglio 64 px, pulsante 28 px.
import { cn } from "@/lib/utils"
import { voteLabel } from "@/lib/vote"

const CENTER = 20
const point = (radius: number, degrees: number): [number, number] => [
  CENTER + radius * Math.cos((degrees * Math.PI) / 180),
  CENTER + radius * Math.sin((degrees * Math.PI) / 180),
]

/** Angolo (in gradi) della tacca `i` (0-9): 270° di arco che parte in basso a sinistra. */
const tickAngle = (i: number) => 135 + (i + 0.5) * 27

export function tickColor(vote: number): string {
  if (vote >= 7) return "var(--tx)"
  if (vote >= 5) return "var(--tx2)"
  return "var(--txd)"
}

export function clampVote(vote: number): number {
  if (Number.isNaN(vote)) return 1
  return Math.max(1, Math.min(10, Math.round(vote)))
}

export default function Quadrant({
  vote,
  size = 20,
  decorative = false,
  className,
}: {
  vote: number
  size?: number
  /** Dentro un pulsante che dice già il voto a parole. */
  decorative?: boolean
  className?: string
}) {
  const v = clampVote(vote)
  const color = tickColor(v)
  const [nx, ny] = point(9.5, tickAngle(v - 1))
  return (
    // biome-ignore lint/a11y/noSvgWithoutTitle: il nome sta in aria-label (e in <title> se non decorativo)
    <svg
      data-slot="quadrant"
      data-vote={v}
      width={size}
      height={size}
      viewBox="0 0 40 40"
      className={cn("shrink-0", className)}
      {...(decorative
        ? { "aria-hidden": true }
        : { role: "img", "aria-label": `Voto ${v} su 10, ${voteLabel(v)}` })}
    >
      {!decorative && <title>{`Voto ${v} su 10, ${voteLabel(v)}`}</title>}
      <circle
        cx={CENTER}
        cy={CENTER}
        r="19"
        fill="var(--bg)"
        stroke={v >= 7 ? "var(--tx)" : "var(--line2)"}
        strokeWidth={v === 10 ? 1.6 : 1}
      />
      {v === 10 && (
        <circle
          data-ring="double"
          cx={CENTER}
          cy={CENTER}
          r="17.3"
          fill="none"
          stroke="var(--tx)"
          strokeWidth="0.8"
        />
      )}
      {Array.from({ length: 10 }, (_, i) => {
        const [x1, y1] = point(11.5, tickAngle(i))
        const [x2, y2] = point(16, tickAngle(i))
        return (
          <line
            key={`tacca-${i}`}
            data-tick={i < v ? "on" : "off"}
            x1={x1.toFixed(2)}
            y1={y1.toFixed(2)}
            x2={x2.toFixed(2)}
            y2={y2.toFixed(2)}
            stroke={i < v ? color : "var(--line2)"}
            strokeWidth="2.4"
            strokeLinecap="round"
          />
        )
      })}
      <line
        data-needle=""
        x1={CENTER}
        y1={CENTER}
        x2={nx.toFixed(2)}
        y2={ny.toFixed(2)}
        stroke="var(--acc)"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      <circle cx={CENTER} cy={CENTER} r="2" fill="var(--acc)" />
    </svg>
  )
}
