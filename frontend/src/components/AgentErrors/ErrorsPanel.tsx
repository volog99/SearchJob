// Errori di /admin (prototipo `errBox`): Aperti/Risolti/Tutti con i numeri, righe, regole attive; «Sviluppo»
// resta dietro «Tecnico».
import { useQuery } from "@tanstack/react-query"
import { useState } from "react"

import { AgentErrorsService, AiService } from "@/client"
import Box from "@/components/Box/Box"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import QueryState from "@/components/Common/QueryState"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useActiveProfile from "@/hooks/useActiveProfile"
import useAuth from "@/hooks/useAuth"
import useExpert from "@/hooks/useExpert"
import { K } from "@/lib/queryKeys"
import AgentErrorCard from "./AgentErrorCard"
import DevErrors from "./DevErrors"
import RulesPanel from "./RulesPanel"
import { roleLabel } from "./roleLabel"
import { SEVERITIES, severityLabel } from "./severity"

const STATUSES: [string, string][] = [
  ["aperto", "Aperti"],
  ["risolto", "Risolti"],
  ["tutti", "Tutti"],
]
const ALL = "tutti" // il Select non ammette il valore vuoto

export default function ErrorsPanel() {
  const { user } = useAuth()
  const { active, isLoading } = useActiveProfile()
  const admin = Boolean(user?.is_superuser)
  const [severity, setSeverity] = useState(ALL)
  const [status, setStatus] = useState("aperto")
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
  })
  const expert = useExpert()
  const needle = search.trim().toLowerCase()
  const match = (level: string, text: string) =>
    (severity === ALL || level === severity) &&
    (!needle || text.toLowerCase().includes(needle))
  const all = errors.data ?? []
  const count = (s: string) =>
    all.filter((e) => s === ALL || e.status === s).length
  const agents = all.filter(
    (e) =>
      (status === ALL || e.status === status) &&
      match(
        e.severity,
        `${roleLabel(e.role, roles.data)} ${e.kind_label} ${e.samples.join(" ")}`,
      ),
  )
  if (isLoading || errors.isLoading) return <PageLoading />
  const list = (
    <>
      {!active && (
        <NoProfile what="Il profilo serve per chiedere al Correttore una proposta di regola." />
      )}
      <Box id="admin-errori" title="Errori degli agenti AI">
        <Tabs
          value={status}
          onValueChange={(v) => v !== status && setStatus(v)}
          className="px-4 py-2"
        >
          <TabsList aria-label="Filtra per stato">
            {STATUSES.map(([value, label]) => (
              <TabsTrigger key={value} value={value}>
                {label}
                <span className="text-muted-foreground ml-1.5 font-mono">
                  {count(value)}
                </span>
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
        <QueryState
          what="gli errori registrati"
          error={errors.error}
          onRetry={() => errors.refetch()}
          empty={Boolean(errors.data) && agents.length === 0}
          emptyTitle={
            all.length === 0
              ? "Nessun errore registrato."
              : "Nessun errore in questa vista."
          }
          emptyDescription="Quando un agente AI sbaglia, l'errore compare qui con la regola che lo evita."
        >
          {agents.map((e) => (
            <AgentErrorCard
              key={e.id}
              error={e}
              admin={admin}
              profileId={active?.id ?? ""}
              roles={roles.data ?? []}
            />
          ))}
        </QueryState>
      </Box>
      <RulesPanel admin={admin} roles={roles.data} />
    </>
  )
  return (
    <div className="flex flex-col gap-4" data-testid="pagina-errori">
      <div className="flex flex-wrap gap-2">
        <Select value={severity} onValueChange={setSeverity}>
          <SelectTrigger className="w-44" aria-label="Livello">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>Tutti i livelli</SelectItem>
            {SEVERITIES.map((s) => (
              <SelectItem key={s} value={s}>
                {severityLabel(s)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Input
          className="max-w-xs"
          placeholder="Cerca negli errori"
          aria-label="Cerca negli errori"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>
      {/* senza dettagli tecnici c'è un solo elenco: niente terza fila di linguette */}
      {expert ? (
        <Tabs defaultValue="agenti">
          <TabsList>
            <TabsTrigger value="agenti">Agenti AI dell'app</TabsTrigger>
            <TabsTrigger value="sviluppo">Sviluppo</TabsTrigger>
          </TabsList>
          <TabsContent value="agenti" className="flex flex-col gap-4 pt-4">
            {list}
          </TabsContent>
          <TabsContent value="sviluppo" className="pt-4">
            <DevErrors data={dev.data} failed={dev.isError} match={match} />
          </TabsContent>
        </Tabs>
      ) : (
        list
      )}
    </div>
  )
}
