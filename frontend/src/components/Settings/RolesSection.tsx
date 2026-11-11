// Ruoli AI (spec Selezione rapida §7): livello, configurazioni con nome e modello per ruolo.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useRef } from "react"

import { AiService, type RoleOut } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useAuth from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import RoleConfigSelect from "./RoleConfigSelect"
import RoleModelRow from "./RoleModelRow"

const LEVELS = [
  {
    id: "economico",
    title: "Economico",
    hint: "Modelli veloci e locali dove possibile",
  },
  {
    id: "bilanciato",
    title: "Bilanciato",
    hint: "Consigliato: qualità alta, costi bassi",
  },
  {
    id: "qualita",
    title: "Massima qualità",
    hint: "Modelli migliori per ogni ruolo",
  },
] as const

/** Ruoli già in ordine dal server: si raggruppano mantenendo l'ordine. */
function byGroup(roles: RoleOut[]): [string, RoleOut[]][] {
  const groups = new Map<string, RoleOut[]>()
  for (const r of roles)
    groups.set(r.group, [...(groups.get(r.group) ?? []), r])
  return [...groups.entries()]
}

export default function RolesSection() {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canEdit = !!user?.is_superuser
  const level = useQuery({
    queryKey: [K.ai, "level"],
    queryFn: () => AiService.getLevel().then((r) => r.data),
  })
  const roles = useQuery({
    queryKey: [K.ai, "roles"],
    queryFn: () => AiService.listRoleSettings().then((r) => r.data),
  })
  const connections = useQuery({
    queryKey: [K.ai, "connections"],
    queryFn: () => AiService.listConnections().then((r) => r.data),
  })
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const onError = handleError.bind(showErrorToast)
  const refresh = () => queryClient.invalidateQueries({ queryKey: [K.ai] })
  const setLevel = useMutation({
    mutationFn: (value: (typeof LEVELS)[number]["id"]) =>
      AiService.setLevel({ body: { level: value } }),
    onError,
    onSettled: refresh,
  })
  const resetting = useRef(false) // blocco sincrono contro il doppio clic (regola 51)
  const reset = useMutation({
    mutationFn: () => AiService.resetRoles(),
    onSuccess: () =>
      showSuccessToast("Tutti i ruoli usano il modello consigliato"),
    onError,
    onSettled: () => {
      resetting.current = false
      return refresh()
    },
  })
  const resetAll = () => {
    if (resetting.current) return
    resetting.current = true
    reset.mutate()
  }
  const list = roles.data ?? []

  return (
    <Card>
      <CardHeader>
        <CardTitle>Ruoli AI</CardTitle>
        <p className="text-sm text-muted-foreground">
          Ogni ruolo è già configurato. Scegli il livello: il modello giusto
          viene scelto in automatico. Puoi anche scegliere un modello diverso
          per un singolo ruolo.
        </p>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {/* le configurazioni con nome sono solo dell'amministratore (spec §7.3) */}
        {canEdit ? <RoleConfigSelect /> : null}
        <fieldset className="grid gap-2 sm:grid-cols-3" disabled={!canEdit}>
          <legend className="sr-only">Livello</legend>
          <span
            role="status"
            className="text-xs text-muted-foreground sm:col-span-3"
          >
            {setLevel.isPending
              ? "Salvataggio…"
              : setLevel.isSuccess
                ? "Salvato"
                : ""}
          </span>
          {LEVELS.map((l) => {
            const active = level.data?.level === l.id
            return (
              <label
                key={l.id}
                className={`cursor-pointer rounded-lg border p-3 ${active ? "border-primary ring-2 ring-primary/30" : ""}`}
              >
                <input
                  type="radio"
                  name="livello"
                  className="mr-2"
                  checked={active}
                  onChange={() => setLevel.mutate(l.id)}
                />
                <span className="font-medium">{l.title}</span>
                <div className="text-xs text-muted-foreground">{l.hint}</div>
              </label>
            )
          })}
        </fieldset>
        {canEdit ? (
          <div>
            <Button
              size="sm"
              variant="outline"
              disabled={reset.isPending}
              onClick={resetAll}
            >
              Tutti al consigliato
            </Button>
          </div>
        ) : null}
        {byGroup(list).map(([group, items]) => (
          <section key={group}>
            <h3 className="text-sm font-semibold text-muted-foreground">
              {group}
            </h3>
            <div className="flex flex-col divide-y">
              {items.map((r) => (
                <RoleModelRow
                  key={`${r.role}-${r.connection_id ?? ""}`}
                  role={r}
                  connections={connections.data ?? []}
                  canEdit={canEdit}
                />
              ))}
            </div>
          </section>
        ))}
        <details>
          <summary className="cursor-pointer text-sm font-medium">
            Avanzate · nomi tecnici dei ruoli
          </summary>
          <ul className="mt-2 text-sm text-muted-foreground">
            {list.map((r) => (
              <li key={r.role}>
                {r.label}: <code>{r.role}</code> (prompt in{" "}
                <code>roles/{r.role}/</code>)
              </li>
            ))}
          </ul>
        </details>
      </CardContent>
    </Card>
  )
}
