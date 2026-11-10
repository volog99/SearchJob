import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useState } from "react"

import { AgentErrorsService, AiService } from "@/client"
import AgentErrorCard from "@/components/AgentErrors/AgentErrorCard"
import DevErrors from "@/components/AgentErrors/DevErrors"
import RulesPanel from "@/components/AgentErrors/RulesPanel"
import { SEVERITIES, severityLabel } from "@/components/AgentErrors/severity"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import Technical from "@/components/Common/Technical"
import { Input } from "@/components/ui/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useActiveProfile from "@/hooks/useActiveProfile"
import useAuth from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout/errori")({
  component: ErrorsPage,
  head: () => ({ meta: [{ title: "Errori - SearchJob" }] }),
})

const STATUSES: [string, string][] = [
  ["", "Tutti"],
  ["aperto", "Aperti"],
  ["risolto", "Risolti"],
]

function ErrorsPage() {
  const { user } = useAuth()
  const { active, isLoading } = useActiveProfile()
  const admin = Boolean(user?.is_superuser)
  const [severity, setSeverity] = useState("")
  const [status, setStatus] = useState("")
  const [search, setSearch] = useState("")
  const errors = useQuery({
    queryKey: ["agent-errors", "list"],
    queryFn: () => AgentErrorsService.listAgentErrors().then((r) => r.data),
  })
  const dev = useQuery({
    queryKey: ["agent-errors", "dev"],
    queryFn: () => AgentErrorsService.listDevErrors().then((r) => r.data),
  })
  const roles = useQuery({
    queryKey: ["ai-roles"],
    queryFn: () => AiService.listRoleSettings().then((r) => r.data),
    enabled: admin,
  })
  const needle = search.trim().toLowerCase()
  const match = (level: string, text: string) =>
    (!severity || level === severity) &&
    (!needle || text.toLowerCase().includes(needle))
  const agents = (errors.data ?? []).filter(
    (e) =>
      (!status || e.status === status) &&
      match(e.severity, `${e.role} ${e.kind_label} ${e.samples.join(" ")}`),
  )
  if (isLoading || errors.isLoading) return <PageLoading />
  return (
    <div className="flex flex-col gap-6" data-testid="pagina-errori">
      <div>
        <h1 className="text-2xl font-bold">Errori</h1>
        <p className="text-muted-foreground">
          Gli errori degli agenti AI e quelli dello sviluppo, con la regola che
          li evita.
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        <select
          className="rounded-md border bg-background px-2 py-1 text-sm"
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
          aria-label="Livello"
        >
          <option value="">Tutti i livelli</option>
          {SEVERITIES.map((s) => (
            <option key={s} value={s}>
              {severityLabel(s)}
            </option>
          ))}
        </select>
        <select
          className="rounded-md border bg-background px-2 py-1 text-sm"
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          aria-label="Stato"
        >
          {STATUSES.map(([value, label]) => (
            <option key={label} value={value}>
              {label}
            </option>
          ))}
        </select>
        <Input
          className="max-w-xs"
          placeholder="Cerca negli errori"
          aria-label="Cerca negli errori"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>
      <Tabs defaultValue="agenti">
        <TabsList>
          <TabsTrigger value="agenti">Agenti AI dell'app</TabsTrigger>
          <Technical>
            <TabsTrigger value="sviluppo">Sviluppo</TabsTrigger>
          </Technical>
        </TabsList>
        <TabsContent value="agenti" className="flex flex-col gap-4 pt-4">
          {!active && (
            <NoProfile what="Il profilo serve per chiedere al Correttore una proposta di regola." />
          )}
          {errors.isError && (
            <p className="text-sm text-destructive" role="alert">
              Impossibile leggere gli errori degli agenti. Riprova ricaricando
              la pagina.
            </p>
          )}
          {errors.data && agents.length === 0 && (
            <p className="text-sm text-muted-foreground">
              Nessun errore registrato.
            </p>
          )}
          {agents.map((e) => (
            <AgentErrorCard
              key={e.id}
              error={e}
              admin={admin}
              profileId={active?.id ?? ""}
              roles={(roles.data ?? []).map((r) => r.role)}
            />
          ))}
          <RulesPanel admin={admin} />
        </TabsContent>
        <TabsContent value="sviluppo" className="pt-4">
          <DevErrors data={dev.data} failed={dev.isError} match={match} />
        </TabsContent>
      </Tabs>
    </div>
  )
}
