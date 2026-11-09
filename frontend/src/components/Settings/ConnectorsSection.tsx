import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { ConnectorsService, PluginsService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useAuth from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"

function errorText(e: unknown) {
  return (
    (e as { body?: { detail?: string | { msg: string }[] } })?.body?.detail ??
    "Operazione non riuscita"
  )
}

/** ⚙ Connettori e plugin: collega, verifica, attiva/disattiva, installa e rimuovi (spec §9.1). */
export default function ConnectorsSection() {
  const { user } = useAuth()
  const admin = Boolean(user?.is_superuser)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const connectors = useQuery({
    queryKey: ["connectors"],
    queryFn: () => ConnectorsService.listConnectors().then((r) => r.data),
  })
  const plugins = useQuery({
    queryKey: ["plugins"],
    queryFn: () => PluginsService.listPlugins().then((r) => r.data),
  })
  const [form, setForm] = useState({
    name: "",
    transport: "http",
    target: "",
    token: "",
  })
  const [replace, setReplace] = useState(false)
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["connectors"] })
    queryClient.invalidateQueries({ queryKey: ["plugins"] })
  }
  const report = (e: unknown) => {
    const d = errorText(e)
    showErrorToast(typeof d === "string" ? d : d.map((x) => x.msg).join("; "))
  }
  const create = useMutation({
    mutationFn: async () => {
      const created = await ConnectorsService.createConnector({
        body: {
          name: form.name,
          transport: form.transport as "http" | "stdio",
          url: form.transport === "http" ? form.target : null,
          command:
            form.transport === "stdio"
              ? form.target.split(/\s+/).filter(Boolean)
              : null,
          token: form.token || null,
        },
      })
      return ConnectorsService.verifyConnector({
        path: { connector_id: created.data?.id ?? "" },
      }).then((r) => r.data)
    },
    onSuccess: (c) => {
      setForm({ name: "", transport: "http", target: "", token: "" })
      if (c?.status === "ok")
        showSuccessToast(`Connettore collegato: ${c.tools.length} strumenti`)
      else
        showErrorToast(`Collegato ma non raggiungibile: ${c?.last_error ?? ""}`)
    },
    onError: report,
    onSettled: refresh,
  })
  const toggle = useMutation({
    mutationFn: ({
      id,
      enabled,
      kind,
    }: {
      id: string
      enabled: boolean
      kind: string
    }): Promise<unknown> =>
      kind === "connector"
        ? ConnectorsService.setEnabled({
            path: { connector_id: id },
            body: { enabled },
          })
        : PluginsService.setEnabled({
            path: { plugin_id: id },
            body: { enabled },
          }),
    onError: report,
    onSettled: refresh,
  })
  const verify = useMutation({
    mutationFn: (id: string) =>
      ConnectorsService.verifyConnector({ path: { connector_id: id } }),
    onError: report,
    onSettled: refresh,
  })
  const remove = useMutation({
    mutationFn: ({
      id,
      kind,
    }: {
      id: string
      kind: string
    }): Promise<unknown> =>
      kind === "connector"
        ? ConnectorsService.deleteConnector({ path: { connector_id: id } })
        : PluginsService.deletePlugin({ path: { plugin_id: id } }),
    onError: report,
    onSettled: refresh,
  })
  const install = useMutation({
    mutationFn: (file: File) =>
      PluginsService.installPlugin({ body: { file }, query: { replace } }),
    onSuccess: () => showSuccessToast("Plugin installato"),
    onError: report,
    onSettled: refresh,
  })
  return (
    <div className="flex max-w-2xl flex-col gap-6 text-sm">
      <section className="flex flex-col gap-3">
        <h3 className="font-semibold">Collega un connettore</h3>
        <p className="text-muted-foreground">
          Un connettore è un server MCP (posta, calendario, documenti…): i suoi
          strumenti diventano utilizzabili nella pagina «Connettori e plugin» e
          dall'assistente. Le azioni con effetti partono solo dopo la tua
          conferma.
        </p>
        <Label htmlFor="conn-name">Nome</Label>
        <Input
          id="conn-name"
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
        />
        <Label htmlFor="conn-type">Tipo</Label>
        <select
          id="conn-type"
          className="h-9 rounded-md border bg-transparent px-2"
          value={form.transport}
          onChange={(e) => setForm({ ...form, transport: e.target.value })}
        >
          <option value="http">Remoto (indirizzo https)</option>
          {admin && <option value="stdio">Locale (comando)</option>}
        </select>
        <Label htmlFor="conn-target">
          {form.transport === "http" ? "Indirizzo" : "Comando"}
        </Label>
        <Input
          id="conn-target"
          placeholder={
            form.transport === "http"
              ? "https://esempio.it/mcp"
              : "npx -y @modelcontextprotocol/server-filesystem /percorso"
          }
          value={form.target}
          onChange={(e) => setForm({ ...form, target: e.target.value })}
        />
        <Label htmlFor="conn-token">
          Token (facoltativo, salvato nella cassaforte)
        </Label>
        <Input
          id="conn-token"
          type="password"
          value={form.token}
          onChange={(e) => setForm({ ...form, token: e.target.value })}
        />
        <Button
          className="self-start"
          disabled={!form.name || !form.target || create.isPending}
          onClick={() => create.mutate()}
        >
          {create.isPending ? "Collego…" : "Collega e verifica"}
        </Button>
        {(connectors.data ?? []).map((c) => (
          <div
            key={c.id}
            className="flex flex-wrap items-center gap-2 rounded-md border p-2"
          >
            <b>{c.name}</b>
            <Badge variant={c.status === "ok" ? "secondary" : "destructive"}>
              {c.status === "ok" ? `${c.tools.length} strumenti` : c.status}
            </Badge>
            {c.last_error && (
              <span className="text-destructive">{c.last_error}</span>
            )}
            <label className="ml-auto flex items-center gap-1">
              <input
                type="checkbox"
                aria-label={`Attivo ${c.name}`}
                checked={c.enabled}
                onChange={(e) =>
                  toggle.mutate({
                    id: c.id,
                    enabled: e.target.checked,
                    kind: "connector",
                  })
                }
              />
              Attivo
            </label>
            <Button
              size="sm"
              variant="outline"
              onClick={() => verify.mutate(c.id)}
            >
              Verifica
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() =>
                window.confirm(`Rimuovere «${c.name}»?`) &&
                remove.mutate({ id: c.id, kind: "connector" })
              }
            >
              Rimuovi
            </Button>
          </div>
        ))}
      </section>
      <section className="flex flex-col gap-3">
        <h3 className="font-semibold">Plugin</h3>
        <p className="text-muted-foreground">
          I plugin aggiungono ruoli AI e comandi pronti; non eseguono codice. Li
          installa l'amministratore.
        </p>
        {admin && (
          <>
            <Label htmlFor="plugin-file">Installa plugin (.zip)</Label>
            <Input
              id="plugin-file"
              type="file"
              accept=".zip"
              onChange={(e) => {
                const file = e.target.files?.[0]
                if (file) install.mutate(file)
                e.target.value = ""
              }}
            />
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={replace}
                onChange={(e) => setReplace(e.target.checked)}
              />
              Aggiorna se è già installato
            </label>
          </>
        )}
        {(plugins.data ?? []).map((p) => (
          <div
            key={p.id}
            className="flex flex-wrap items-center gap-2 rounded-md border p-2"
          >
            <b>{p.name}</b>
            <span className="text-muted-foreground">
              v{p.version} · {p.commands.length} comandi
            </span>
            {admin && (
              <>
                <label className="ml-auto flex items-center gap-1">
                  <input
                    type="checkbox"
                    aria-label={`Attivo ${p.name}`}
                    checked={p.enabled}
                    onChange={(e) =>
                      toggle.mutate({
                        id: p.id,
                        enabled: e.target.checked,
                        kind: "plugin",
                      })
                    }
                  />
                  Attivo
                </label>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() =>
                    window.confirm(`Rimuovere il plugin «${p.name}»?`) &&
                    remove.mutate({ id: p.id, kind: "plugin" })
                  }
                >
                  Rimuovi
                </Button>
              </>
            )}
          </div>
        ))}
      </section>
    </div>
  )
}
