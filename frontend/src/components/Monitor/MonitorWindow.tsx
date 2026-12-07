// Finestra del monitor (spec 2026-12-05-monitor): stato in alto, filtri, eventi in diretta, pausa.
import { useQuery } from "@tanstack/react-query"
import { Pause, Play } from "lucide-react"
import { useEffect, useState } from "react"

import { AiService } from "@/client"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { K } from "@/lib/queryKeys"
import { cn } from "@/lib/utils"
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
      <header className="border-b border-[var(--line)]">
        <div className="flex h-10 items-center justify-between gap-2 border-b border-[var(--line)] bg-[var(--s2)] px-3">
          <h1 className="text-sm font-semibold">Monitor SearchJob</h1>
          {!denied && (
            <Button
              size="sm"
              variant="ghost"
              className="h-8"
              aria-pressed={paused}
              onClick={() => setPaused(!paused)}
            >
              {paused ? <Play aria-hidden /> : <Pause aria-hidden />}
              {paused ? "Riprendi" : "Pausa"}
            </Button>
          )}
        </div>
        {!denied && (
          <div className="flex flex-col gap-2 px-3 py-2">
            <StatusHeader connected={connected} onDenied={deny} />
            <fieldset className="grid grid-cols-4 gap-0.5 rounded-[9px] bg-background p-[3px] shadow-seg">
              <legend className="sr-only">Filtro degli eventi</legend>
              {FILTERS.map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  aria-pressed={filter === value}
                  onClick={() => setFilter(value)}
                  className={cn(
                    "h-7 cursor-pointer rounded-md px-2 text-sm font-medium focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
                    filter === value
                      ? "bg-surface-3 text-foreground shadow-seg-on"
                      : "text-muted-foreground hover:text-foreground",
                  )}
                >
                  {label}
                </button>
              ))}
            </fieldset>
          </div>
        )}
      </header>
      {denied ? (
        <div className="p-3">
          <Alert variant="warning">
            <AlertDescription>
              <p>
                L'accesso non è più valido: il monitor si è fermato e ha
                svuotato la vista. Serve un account amministratore.
              </p>
              <a
                className="underline"
                href="/login"
                target="_blank"
                rel="noopener"
              >
                Accedi
              </a>
            </AlertDescription>
          </Alert>
        </div>
      ) : (
        <>
          {connected === false && (
            <Alert variant="warning" role="status" className="mx-3 mt-2 w-auto">
              <AlertDescription>Mi ricollego…</AlertDescription>
            </Alert>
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
