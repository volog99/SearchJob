import { Link } from "@tanstack/react-router"
import { useState } from "react"

import type { DashboardErrorSummary } from "@/client"
import { SeverityBadge } from "@/components/AgentErrors/severity"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

const NO_SOLUTION = "Nessuna soluzione ancora: proponila"

/** Riquadro «Errori»: gli ultimi 5, prima gli agenti AI e poi lo sviluppo; «Espandi» mostra tutto. */
export default function Errors({ items }: { items: DashboardErrorSummary[] }) {
  const [open, setOpen] = useState(false)
  const clip = open ? "" : "truncate"
  return (
    <Card data-testid="dashboard-errori">
      <CardHeader className="flex flex-row items-center justify-between gap-2">
        <CardTitle>Errori</CardTitle>
        <div className="flex items-center gap-2">
          {items.length > 0 && (
            <Button
              variant="ghost"
              size="sm"
              aria-expanded={open}
              onClick={() => setOpen(!open)}
            >
              {open ? "Riduci" : "Espandi"}
            </Button>
          )}
          <Link
            to="/admin"
            search={{ tab: "errori" }}
            className="text-sm text-primary underline"
          >
            Tutti gli errori
          </Link>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        {items.length === 0 && (
          <p className="text-muted-foreground">Nessun errore registrato.</p>
        )}
        {items.map((e) => (
          <div
            key={`${e.source}-${e.id}`}
            className="flex min-w-0 flex-col gap-0.5"
          >
            <div className="flex items-center gap-2">
              <SeverityBadge value={e.severity} />
              <span className="font-medium">{e.role}</span>
            </div>
            <p className={clip}>{e.description}</p>
            <p className={`${clip} text-muted-foreground`}>
              {e.solution || NO_SOLUTION}
            </p>
            {open && (e.samples ?? []).length > 0 && (
              <ul className="list-disc pl-5 text-muted-foreground">
                {(e.samples ?? []).map((s, i) => (
                  <li key={`${i}-${s}`}>{s}</li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </CardContent>
    </Card>
  )
}
