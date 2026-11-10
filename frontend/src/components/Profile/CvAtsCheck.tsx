// Controllo finale del PDF come lo rilegge un filtro online (spec Fase 11 §E.2), salvato con ogni CV generato.
export type AtsPdf = {
  score: number
  caps: string[]
  warnings: string[]
  checks: { text: string; ok: boolean }[]
}

export default function CvAtsCheck({ check }: { check?: AtsPdf }) {
  if (!check) return null
  return (
    <div className="flex flex-col gap-1 text-sm" data-testid="controllo-ats">
      <span>
        Lettura dei filtri online (ATS):{" "}
        <strong className="tabular-nums">{check.score}/100</strong>
      </span>
      <ul className="flex flex-col gap-0.5">
        {check.checks.map((c) => (
          <li key={c.text} className={c.ok ? "text-success" : "text-warning"}>
            {c.ok ? "✓" : "△"} {c.text}
          </li>
        ))}
      </ul>
      {[...check.caps, ...check.warnings].map((w) => (
        <p key={w} className="text-muted-foreground">
          {w}
        </p>
      ))}
    </div>
  )
}
