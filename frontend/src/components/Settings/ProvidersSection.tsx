import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { AiService, type ProviderConnection } from "@/client"
import CatalogPicker from "@/components/Common/CatalogPicker"
import { catalogQuery } from "@/components/Common/catalogQuery"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

// L'elenco dei provider arriva dal catalogo (`catalog/providers.yaml`), non è più scritto qui.
function useProviders() {
  const { data } = useQuery(catalogQuery("provider", "", "", 200))
  const items = data?.items ?? []
  return (id: string) => items.find((p) => p.id === id)
}

type VerifyState = { ok: boolean; error?: string | null; models?: string[] }

function ConnectionCard({ conn }: { conn: ProviderConnection }) {
  const providerOf = useProviders()
  const queryClient = useQueryClient()
  const [state, setState] = useState<VerifyState | null>(null)
  const verify = useMutation({
    mutationFn: () =>
      AiService.verifyConnection({ path: { conn_id: conn.id ?? "" } }),
    onSuccess: (res) => setState(res.data),
  })
  const remove = useMutation({
    mutationFn: () =>
      AiService.deleteConnection({ path: { conn_id: conn.id ?? "" } }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["ai"] }),
  })
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3">
      <div>
        <div className="font-medium">{conn.label}</div>
        <div className="text-sm text-muted-foreground">
          {providerOf(conn.provider)?.label ?? conn.provider}
          {conn.monthly_budget_eur
            ? ` · budget ${conn.monthly_budget_eur} €/mese`
            : ""}
        </div>
        {state && (
          <div className="mt-1 text-sm">
            {state.ok ? (
              <Badge>Verificato · {state.models?.length ?? 0} modelli</Badge>
            ) : (
              <span className="text-destructive">Errore: {state.error}</span>
            )}
          </div>
        )}
      </div>
      <div className="flex gap-2">
        <Button
          variant="outline"
          onClick={() => verify.mutate()}
          disabled={verify.isPending}
        >
          Verifica
        </Button>
        <Button
          variant="ghost"
          onClick={() => remove.mutate()}
          aria-label={`Elimina ${conn.label}`}
        >
          Elimina
        </Button>
      </div>
    </div>
  )
}

export default function ProvidersSection() {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [provider, setProvider] = useState("anthropic")
  const [label, setLabel] = useState("")
  const [apiKey, setApiKey] = useState("")
  const [budget, setBudget] = useState("")
  const providerOf = useProviders()
  const chosen = providerOf(provider)
  const local = chosen?.data?.tipo === "locale"
  const { data } = useQuery({
    queryKey: ["ai", "connections"],
    queryFn: () => AiService.listConnections().then((r) => r.data),
  })
  const create = useMutation({
    mutationFn: () =>
      AiService.createConnection({
        body: {
          kind: local ? "locale" : "api",
          provider,
          label: label || chosen?.label || provider,
          api_key: local ? null : apiKey || null,
          monthly_budget_eur: budget ? Number(budget) : null,
        },
      }),
    onSuccess: () => {
      showSuccessToast("Collegamento aggiunto")
      setLabel("")
      setApiKey("")
      setBudget("")
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["ai"] }),
  })

  return (
    <Card>
      <CardHeader>
        <CardTitle>Provider collegati</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {(data ?? []).map((conn) => (
          <ConnectionCard key={conn.id} conn={conn} />
        ))}
        {data?.length === 0 && (
          <p className="text-sm text-muted-foreground">
            Nessun provider collegato. Aggiungine uno per usare l'AI.
          </p>
        )}
        <form
          className="grid gap-3 rounded-lg border p-3 sm:grid-cols-2"
          onSubmit={(e) => {
            e.preventDefault()
            create.mutate()
          }}
        >
          <div className="flex flex-col gap-1">
            <Label htmlFor="provider">Provider</Label>
            <CatalogPicker
              id="provider"
              type="provider"
              allowCustom={false}
              placeholder="Scegli un provider…"
              value={[{ id: provider, label: chosen?.label ?? provider }]}
              onChange={(v) => setProvider(v[0]?.id ?? "anthropic")}
            />
            {chosen?.description && (
              <span className="text-xs text-muted-foreground">
                {chosen.description}
              </span>
            )}
          </div>
          <div className="flex flex-col gap-1">
            <Label htmlFor="conn-label">Nome (facoltativo)</Label>
            <Input
              id="conn-label"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
            />
          </div>
          {!local && (
            <div className="flex flex-col gap-1">
              <Label htmlFor="api-key">Chiave API</Label>
              <Input
                id="api-key"
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
              />
            </div>
          )}
          <div className="flex flex-col gap-1">
            <Label htmlFor="budget">Budget mensile in € (facoltativo)</Label>
            <Input
              id="budget"
              inputMode="decimal"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
            />
          </div>
          <div className="sm:col-span-2">
            <Button type="submit" disabled={create.isPending}>
              Collega
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}
