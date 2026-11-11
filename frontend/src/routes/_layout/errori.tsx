import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useState } from "react"

import { AgentErrorsService, AiService } from "@/client"
import AgentErrorCard from "@/components/AgentErrors/AgentErrorCard"
import DevErrors from "@/components/AgentErrors/DevErrors"
import RulesPanel from "@/components/AgentErrors/RulesPanel"
import { SEVERITIES, severityLabel } from "@/components/AgentErrors/severity"
import PageHeader from "@/components/Common/PageHeader"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import QueryState from "@/components/Common/QueryState"
import Technical from "@/components/Common/Technical"
import { Input } from "@/components/ui/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useActiveProfile from "@/hooks/useActiveProfile"
import useAuth from "@/hooks/useAuth"
import { K } from "@/lib/queryKeys"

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
    queryKey: [K.agentErrors, "list"],
    queryFn: () => AgentErrorsService.listAgentErrors().then((r) => r.data),
  })
  const dev = useQuery({
    queryKey: [K.agentErrors, "dev"],
    queryFn: () => AgentErrorsService.listDevErrors().then((r) => r.data),
  })
  const roles = useQuery({
    queryKey: [K.aiRoles],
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
      <PageHeader
        className="mb-0"
        title="Errori"
        subtitle="Gli errori degli agenti AI e quelli dello sviluppo, con la regola che li evita."
      />
      <div className="flex flex-wrap gap-2">
        <select
          className="h-9 rounded-md border bg-background px-2 text-sm"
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
        <Tabs
          value={status}
          onValueChange={(v) => v !== status && setStatus(v)}
        >
          <TabsList aria-label="Filtra per stato">
            {STATUSES.map(([value, label]) => (
              <TabsTrigger key={label} value={value}>
                {label}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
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
          <QueryState
            what="gli errori registrati"
            error={errors.error}
            onRetry={() => errors.refetch()}
            empty={Boolean(errors.data) && agents.length === 0}
            emptyTitle="Nessun errore registrato."
            emptyDescription="Quando un agente AI sbaglia, l'errore compare qui con la regola che lo evita."
          >
            {agents.map((e) => (
              <AgentErrorCard
                key={e.id}
                error={e}
                admin={admin}
                profileId={active?.id ?? ""}
                roles={(roles.data ?? []).map((r) => r.role)}
              />
            ))}
          </QueryState>
          <RulesPanel admin={admin} />
        </TabsContent>
        <TabsContent value="sviluppo" className="pt-4">
          <DevErrors data={dev.data} failed={dev.isError} match={match} />
        </TabsContent>
      </Tabs>
    </div>
  )
}
