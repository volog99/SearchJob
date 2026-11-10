// «Attività in corso» (grafica §6): i lavori in sottofondo con barra e fasi; vuoto = un invito.
import { Link } from "@tanstack/react-router"

import type { TaskOut } from "@/client"
import Phases from "@/components/Common/Phases"
import { taskPhases } from "@/components/Tasks/TaskProgress"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"

export default function Activity({ tasks }: { tasks: TaskOut[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Attività in corso</CardTitle>
      </CardHeader>
      <CardContent className="text-sm" data-testid="attivita-in-corso">
        {tasks.length === 0 ? (
          <p className="text-muted-foreground">
            Nessuna attività in corso.{" "}
            <Link to="/annunci" className="text-foreground underline">
              Avvia una ricerca
            </Link>
          </p>
        ) : (
          <ul className="flex flex-col gap-4">
            {tasks.map((t) => {
              const phases = taskPhases(t)
              return (
                <li key={t.id} className="flex flex-col gap-2">
                  <Progress
                    value={t.progress ?? undefined}
                    indeterminate={t.progress == null}
                    label={t.detail || t.label}
                    aria-label={`${t.label}: ${t.progress ?? 0}%`}
                  />
                  {phases.length > 0 && (
                    <Phases items={phases} className="text-xs" />
                  )}
                </li>
              )
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
