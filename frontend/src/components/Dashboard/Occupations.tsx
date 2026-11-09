import { Link } from "@tanstack/react-router"

import type { Occupations as OccupationsData } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

const MARK: Record<string, string> = { ok: "✓", missing: "✗", unknown: "?" }
const HINT: Record<string, string> = {
  ok: "soddisfatto",
  missing: "non soddisfatto",
  unknown: "dato assente nel profilo",
}

/** Mansioni più richieste con e senza requisiti; clic → Annunci filtrati per mansione e periodo. */
export default function Occupations({
  data,
  days,
  pertinentOnly,
  onToggle,
}: {
  data: OccupationsData
  days: number
  pertinentOnly: boolean
  onToggle: (value: boolean) => void
}) {
  const link = (label: string) => (
    <Link
      to="/annunci"
      search={{ mansione: label, giorni: days || undefined }}
      className="font-medium underline"
    >
      {label}
    </Link>
  )
  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
        <CardTitle>Mansioni</CardTitle>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={pertinentOnly}
            onChange={(e) => onToggle(e.target.checked)}
          />
          Solo pertinenti
        </label>
      </CardHeader>
      <CardContent
        className="grid gap-6 text-sm lg:grid-cols-2"
        data-testid="mansioni"
      >
        <div>
          <h3 className="mb-2 font-medium">Con requisiti</h3>
          {data.with_requirements.length === 0 ? (
            <p className="text-muted-foreground">
              Nessun annuncio con requisiti nel periodo.
            </p>
          ) : (
            <ul className="flex flex-col gap-2">
              {data.with_requirements.map((o) => (
                <li key={o.label}>
                  {link(o.label)}{" "}
                  <span className="tabular-nums text-muted-foreground">
                    ({o.count})
                  </span>
                  <div className="text-muted-foreground">
                    {(o.requirements ?? []).map((r) => (
                      <span
                        key={`${r.tipo}-${r.valore}`}
                        className="mr-3"
                        title={HINT[r.status]}
                      >
                        {MARK[r.status]} {r.valore} {r.pct}%
                      </span>
                    ))}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <h3 className="mb-2 font-medium">Senza requisiti</h3>
          {data.without_requirements.length === 0 ? (
            <p className="text-muted-foreground">
              Nessun annuncio senza requisiti nel periodo.
            </p>
          ) : (
            <ul className="flex flex-col gap-1">
              {data.without_requirements.map((o) => (
                <li key={o.label}>
                  {link(o.label)}{" "}
                  <span className="tabular-nums text-muted-foreground">
                    ({o.count})
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
