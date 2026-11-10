import { useQuery } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"
import { useState } from "react"

import { DashboardService } from "@/client"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import Technical from "@/components/Common/Technical"
import ApiKeys from "@/components/Dashboard/ApiKeys"
import Errors from "@/components/Dashboard/Errors"
import Funnel from "@/components/Dashboard/Funnel"
import Occupations from "@/components/Dashboard/Occupations"
import SystemStatus from "@/components/Dashboard/SystemStatus"
import TodoList from "@/components/Dashboard/TodoList"
import TopJobs from "@/components/Dashboard/TopJobs"
import Totals from "@/components/Dashboard/Totals"
import Trend from "@/components/Dashboard/Trend"
import { Card, CardContent } from "@/components/ui/card"
import useActiveProfile from "@/hooks/useActiveProfile"
import useAuth from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout/")({
  component: Dashboard,
  head: () => ({ meta: [{ title: "Dashboard - SearchJob" }] }),
})

const PERIODS: [number, string][] = [
  [7, "7 giorni"],
  [30, "30 giorni"],
  [90, "90 giorni"],
  [0, "Tutto"],
]
const KEY = "searchjob.dashboard"

function load(): { days: number; pertinent: boolean } {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "{}")
    return {
      days: typeof saved.days === "number" ? saved.days : 30,
      pertinent: Boolean(saved.pertinent),
    }
  } catch {
    return { days: 30, pertinent: false } // archivio del browser non disponibile: predefiniti
  }
}

function save(value: { days: number; pertinent: boolean }) {
  try {
    localStorage.setItem(KEY, JSON.stringify(value))
  } catch {
    // preferenza solo locale: se non si può salvare, si continua
  }
}

function Dashboard() {
  const { active, isLoading, isError } = useActiveProfile()
  const { user } = useAuth()
  const [prefs, setPrefs] = useState(load)
  const update = (patch: Partial<typeof prefs>) => {
    const next = { ...prefs, ...patch }
    setPrefs(next)
    save(next)
  }
  const id = active?.id ?? ""
  const data = useQuery({
    queryKey: ["dashboard", id, prefs.days, prefs.pertinent],
    queryFn: () =>
      DashboardService.readDashboard({
        query: {
          profile_id: id,
          days: prefs.days,
          pertinent_only: prefs.pertinent,
        },
      }).then((r) => r.data),
    enabled: Boolean(id),
  })
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        testId="dashboard-senza-profilo"
        error={isError}
        what="La dashboard si riempie con annunci e candidature."
      />
    )
  const d = data.data
  return (
    <div className="flex flex-col gap-6" data-testid="dashboard">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Dashboard</h1>
          <p className="text-muted-foreground">
            La tua ricerca di lavoro a colpo d'occhio.
          </p>
        </div>
        <fieldset
          className="flex gap-1 rounded-lg border p-1"
          aria-label="Periodo"
        >
          {PERIODS.map(([days, label]) => (
            <button
              key={label}
              type="button"
              aria-pressed={prefs.days === days}
              onClick={() => update({ days })}
              className={`rounded-md px-3 py-1 text-sm touch:py-2.5 ${prefs.days === days ? "bg-foreground text-background" : ""}`}
            >
              {label}
            </button>
          ))}
        </fieldset>
      </div>
      {d && (
        <>
          <Totals totals={d.totals} />
          {d.totals.jobs.value === 0 && d.funnel.inviate === 0 && (
            <Card data-testid="dashboard-vuota">
              <CardContent className="p-5 text-sm">
                Ancora nessun annuncio nel periodo.{" "}
                <Link to="/annunci" className="text-primary underline">
                  Avvia la prima ricerca
                </Link>
              </CardContent>
            </Card>
          )}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2 [&>*]:min-w-0">
            <TodoList items={d.todo} />
            <TopJobs jobs={d.top_jobs} />
          </div>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2 [&>*]:min-w-0">
            <Trend days={d.trend} />
            <Funnel funnel={d.funnel} />
          </div>
          <Occupations
            data={d.occupations}
            days={prefs.days}
            pertinentOnly={prefs.pertinent}
            onToggle={(pertinent) => update({ pertinent })}
          />
          <Technical>
            <Errors items={d.errors ?? []} />
          </Technical>
        </>
      )}
      {/* chiavi dell'amministratore: per gli altri utenti il riquadro non c'è */}
      {user?.is_superuser && (
        <ApiKeys keys={d?.keys} loading={data.isLoading} error={data.isError} />
      )}
      {d && (
        <Technical>
          <SystemStatus system={d.system} />
        </Technical>
      )}
    </div>
  )
}
