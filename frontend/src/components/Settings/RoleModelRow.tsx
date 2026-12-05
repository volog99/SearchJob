// Una riga dei Ruoli AI (spec Selezione rapida §7.2 e §7.4): modello scelto, avvisi e riserva.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { AiService, type ProviderConnection, type RoleOut } from "@/client"
import CatalogPicker from "@/components/Common/CatalogPicker"
import { catalogQuery } from "@/components/Common/catalogQuery"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const FALLBACKS = [
  { id: "consigliato", title: "Usa il consigliato" },
  { id: "solo_locali", title: "Solo modelli locali" },
  { id: "fermati", title: "Fermati e avvisami" },
] as const
type Fallback = (typeof FALLBACKS)[number]["id"]

type Choice = {
  mode: "auto" | "fisso"
  connection_id?: string | null
  model?: string | null
  fallback?: Fallback
}
// «Automatico» riporta anche la riserva a quella predefinita: con «fermati» il ruolo la perderebbe senza dirlo
const AUTO: Choice = { mode: "auto", fallback: "consigliato" }

function since(value: string | null): string {
  if (!value) return ""
  const day = new Date(
    value.endsWith("Z") || value.includes("+") ? value : `${value}Z`,
  )
  return ` (dal ${day.getDate()}/${day.getMonth() + 1})`
}

export default function RoleModelRow({
  role,
  connections,
  canEdit,
}: {
  role: RoleOut
  connections: ProviderConnection[]
  canEdit: boolean
}) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  // Nome del provider da catalog/providers.yaml («DeepSeek», non «Deepseek»)
  const providerList = useQuery(catalogQuery("provider", "", "", 200)).data
  const providerNames = new Map(
    (providerList?.items ?? []).map((p) => [p.id, p.label]),
  )
  const [connectionId, setConnectionId] = useState(role.connection_id ?? "")
  const save = useMutation({
    mutationFn: (body: Choice) =>
      AiService.setRole({ path: { role: role.role }, body }),
    onError: handleError.bind(showErrorToast),
    // regole: ok, «Salvataggio…» resta fino alla rilettura voluta (errore 321)
    onSettled: () => queryClient.invalidateQueries({ queryKey: [K.ai] }),
  })
  const connection = connections.find((c) => c.id === connectionId)
  const fixed = role.mode === "fisso" && !!role.model
  const best = role.recommendation.best
  const id = `ruolo-${role.role}`

  const chooseConnection = (value: string) => {
    setConnectionId(value)
    if (!value) save.mutate(AUTO)
  }
  const chooseModel = (model: string | null) =>
    model && connectionId
      ? save.mutate({ mode: "fisso", connection_id: connectionId, model })
      : save.mutate(AUTO)
  const backToRecommended = () => {
    setConnectionId("")
    save.mutate(AUTO)
  }

  return (
    <div className="flex flex-col gap-2 py-3" id={id}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="font-medium">{role.label}</div>
          <div className="text-sm text-muted-foreground">
            {role.description}
          </div>
        </div>
        <div className="text-sm text-muted-foreground">
          Consigliato: {best ? best.id : "nessun modello adatto"}
          {/* «Salvato» solo dopo la risposta del server (regola 62) */}
          <span role="status" className="ml-2">
            {save.isPending ? "Salvataggio…" : save.isSuccess ? "Salvato" : ""}
          </span>
        </div>
      </div>
      {connections.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          Aggiungi una chiave per scegliere un modello
        </p>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label={`Chiave per «${role.label}»`}
            className="h-9 rounded-md border bg-background px-2"
            value={connectionId}
            disabled={!canEdit}
            onChange={(e) => chooseConnection(e.target.value)}
          >
            <option value="">Automatico (consigliato)</option>
            {connections.map((c) => (
              <option key={c.id} value={c.id}>
                {providerNames.get(c.provider) ?? c.provider} · {c.label}
              </option>
            ))}
          </select>
          {connection ? (
            <div className="min-w-56 flex-1">
              <CatalogPicker
                id={`${id}-modello`}
                type="modelli"
                provider={connection.provider}
                allowCustom
                disabled={!canEdit}
                placeholder="Scegli il modello"
                value={
                  role.model && role.connection_id === connectionId
                    ? [{ id: role.model, label: role.model }]
                    : []
                }
                onChange={(values) =>
                  chooseModel(values[0]?.id ?? values[0]?.label ?? null)
                }
              />
            </div>
          ) : null}
          {fixed && canEdit ? (
            <Button size="sm" variant="ghost" onClick={backToRecommended}>
              Torna al consigliato
            </Button>
          ) : null}
        </div>
      )}
      {role.warnings.map((w) => (
        <p key={w} className="text-sm text-warning">
          {w}
        </p>
      ))}
      {role.in_reserve ? (
        <p className="text-sm text-warning">
          In riserva: usa {role.in_reserve.model}
          {role.in_reserve.reason ? ` perché ${role.in_reserve.reason}` : ""}
          {since(role.in_reserve.since)}
        </p>
      ) : null}
      {fixed ? (
        <label className="flex flex-wrap items-center gap-2 text-sm">
          Se il modello non risponde:
          <select
            className="h-8 rounded-md border bg-background px-2"
            value={role.fallback}
            disabled={!canEdit}
            onChange={(e) =>
              save.mutate({
                mode: "fisso",
                connection_id: role.connection_id,
                model: role.model,
                fallback: e.target.value as Fallback,
              })
            }
          >
            {FALLBACKS.map((f) => (
              <option key={f.id} value={f.id}>
                {f.title}
              </option>
            ))}
          </select>
        </label>
      ) : null}
    </div>
  )
}
