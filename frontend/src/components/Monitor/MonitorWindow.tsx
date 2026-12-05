// Finestra del monitor (spec 2026-12-05-monitor): stato in alto, filtri, eventi in diretta, pausa.
import { useQuery } from "@tanstack/react-query"
import { Pause, Play } from "lucide-react"
import { useEffect, useState } from "react"

import { AiService } from "@/client"
import { Button } from "@/components/ui/button"
import { K } from "@/lib/queryKeys"
import EventList from "./EventList"
import { type Filter, isRunning } from "./model"
import StatusHeader from "./StatusHeader"
import { useMonitorStream } from "./useMonitorStream"

const FILTERS: [Filter, string][] = [
  ["tutto", "Tutto"],
  ["ai", "AI"],
  ["fonti", "Fonti"],
  ["errori", "Errori"],
]

export default function MonitorWindow() {
  const { groups, connected, denied, deny, paused, setPaused } =
    useMonitorStream()
  const [filter, setFilter] = useState<Filter>("tutto")
  const [now, setNow] = useState(() => Date.now())
  const running = groups.some(
    (g) => (g.head && isRunning(g.head)) || g.rows.some(isRunning),
  )
  useEffect(() => {
    if (!running || paused) return
    setNow(Date.now())
    const id = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(id)
  }, [running, paused])
  const roles = useQuery({
    queryKey: [K.monitorRoles],
    // senza etichette si mostra il nome del ruolo: un errore qui non tocca la finestra
    queryFn: async () => {
      try {
        const { data } = await AiService.listRoleSettings()
        return Object.fromEntries(data.map((r) => [r.role, r.label]))
      } catch {
        return {}
      }
    },
    enabled: !denied,
  })

  return (
    <main className="flex h-svh flex-col bg-background text-foreground">
      <header className="flex flex-col gap-2 border-b bg-card p-3">
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-base font-semibold">Monitor SearchJob</h1>
          {!denied && (
            <Button
              size="sm"
              variant="ghost"
              aria-pressed={paused}
              onClick={() => setPaused(!paused)}
            >
              {paused ? <Play aria-hidden /> : <Pause aria-hidden />}
              {paused ? "Riprendi" : "Pausa"}
            </Button>
          )}
        </div>
        {!denied && (
          <>
            <StatusHeader connected={connected} onDenied={deny} />
            <fieldset className="flex gap-1">
              <legend className="sr-only">Filtro degli eventi</legend>
              {FILTERS.map(([value, label]) => (
                <Button
                  key={value}
                  size="sm"
                  variant={filter === value ? "secondary" : "ghost"}
                  aria-pressed={filter === value}
                  onClick={() => setFilter(value)}
                >
                  {label}
                </Button>
              ))}
            </fieldset>
          </>
        )}
      </header>
      {denied ? (
        <div className="flex flex-col gap-3 p-3 text-sm" role="alert">
          <p>
            L'accesso non è più valido: il monitor si è fermato e ha svuotato la
            vista. Serve un account amministratore.
          </p>
          <a className="underline" href="/login" target="_blank" rel="noopener">
            Accedi
          </a>
        </div>
      ) : (
        <>
          {connected === false && (
            <p role="status" className="bg-warning-soft px-3 py-1 text-xs">
              Mi ricollego…
            </p>
          )}
          <EventList
            groups={groups}
            filter={filter}
            now={now}
            roles={roles.data ?? {}}
          />
        </>
      )}
    </main>
  )
}
