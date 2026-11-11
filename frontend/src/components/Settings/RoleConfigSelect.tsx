// Configurazioni con nome dei ruoli AI (spec Selezione rapida §7.3): una sola attiva.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useRef, useState } from "react"

import { AiService, type RoleConfigOut } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

type Editing = null | "new" | "rename"

export default function RoleConfigSelect() {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [editing, setEditing] = useState<Editing>(null)
  const [name, setName] = useState("")
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [warnings, setWarnings] = useState<string[]>([])
  const { data } = useQuery({
    queryKey: [K.ai, "configs"],
    queryFn: () => AiService.listRoleConfigs().then((r) => r.data),
  })
  const configs = data ?? []
  const active = configs.find((c) => c.active)
  const busy = useRef(false) // blocco sincrono contro il doppio invio (regola 51)
  const once = (send: () => void) => {
    if (busy.current) return
    busy.current = true
    send()
  }
  const done = () => {
    busy.current = false
    return queryClient.invalidateQueries({ queryKey: [K.ai] })
  }
  const onError = handleError.bind(showErrorToast)

  const activate = useMutation({
    mutationFn: (id: string) =>
      AiService.activateRoleConfig({ path: { config_id: id } }),
    onSuccess: (r) => {
      setWarnings(r.data.warnings)
      showSuccessToast(`Configurazione «${r.data.config.name}» attiva`)
    },
    onError,
    onSettled: done,
  })
  const create = useMutation({
    mutationFn: (value: string) =>
      AiService.createRoleConfig({ body: { name: value } }),
    onSuccess: (r) => showSuccessToast(`Salvata come «${r.data.name}»`),
    onError,
    onSettled: done,
  })
  const update = useMutation({
    mutationFn: (body: { name?: string; update_from_current?: boolean }) =>
      AiService.updateRoleConfig({
        path: { config_id: active?.id ?? "" },
        body,
      }),
    onError,
    onSettled: done,
  })
  const remove = useMutation({
    mutationFn: (id: string) =>
      AiService.deleteRoleConfig({ path: { config_id: id } }),
    onSuccess: () => showSuccessToast("Configurazione eliminata"),
    onError,
    onSettled: done,
  })

  const open = (mode: Editing) => {
    setEditing(mode)
    setName(mode === "rename" ? (active?.name ?? "") : "")
    setConfirmDelete(false)
  }
  const submit = () => {
    if (editing === "new") once(() => create.mutate(name))
    else if (editing === "rename") once(() => update.mutate({ name }))
    setEditing(null)
  }
  const custom = (c?: RoleConfigOut) => c && !c.builtin

  return (
    <div className="flex flex-col gap-2 rounded-lg border p-3">
      <div className="flex flex-wrap items-center gap-2">
        <label htmlFor="ruoli-configurazione" className="text-sm font-medium">
          Configurazione:
        </label>
        <select
          id="ruoli-configurazione"
          className="h-9 rounded-md border bg-background px-2"
          value={active?.id ?? ""}
          disabled={activate.isPending}
          onChange={(e) => {
            const id = e.target.value
            if (id) once(() => activate.mutate(id))
          }}
        >
          {active ? null : <option value="">Scelte attuali</option>}
          {configs.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        {active?.modified ? <Badge variant="outline">modificata</Badge> : null}
        <Button size="sm" variant="outline" onClick={() => open("new")}>
          {active?.modified ? "Salva come nuova" : "Salva come…"}
        </Button>
        {active?.modified && custom(active) ? (
          <Button
            size="sm"
            variant="outline"
            onClick={() =>
              once(() => update.mutate({ update_from_current: true }))
            }
          >
            Aggiorna «{active.name}»
          </Button>
        ) : null}
        {custom(active) ? (
          <>
            <Button size="sm" variant="ghost" onClick={() => open("rename")}>
              Rinomina
            </Button>
            <Button
              size="sm"
              variant={confirmDelete ? "destructive" : "ghost"}
              onClick={() => {
                if (!confirmDelete) return setConfirmDelete(true)
                setConfirmDelete(false)
                if (active) once(() => remove.mutate(active.id))
              }}
            >
              {confirmDelete ? "Conferma eliminazione" : "Elimina"}
            </Button>
          </>
        ) : null}
      </div>
      {editing ? (
        <form
          className="flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            submit()
          }}
        >
          <Input
            aria-label="Nome della configurazione"
            className="h-9 max-w-xs"
            placeholder="Es. Economica (facoltativo)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            autoFocus
          />
          <Button size="sm" type="submit">
            {editing === "new" ? "Salva" : "Rinomina"}
          </Button>
          <Button
            size="sm"
            variant="ghost"
            type="button"
            onClick={() => setEditing(null)}
          >
            Annulla
          </Button>
        </form>
      ) : null}
      {warnings.map((w) => (
        <p key={w} className="text-sm text-warning">
          {w}
        </p>
      ))}
    </div>
  )
}
