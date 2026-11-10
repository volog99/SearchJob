import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { type CatalogItem, ConnectorsService, PluginsService } from "@/client"
import CatalogPicker from "@/components/Common/CatalogPicker"
import type { CatalogValue } from "@/components/Common/catalogValue"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useAuth from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"
import ConnectorSetupCard from "./ConnectorSetupCard"
import CustomConnectorForm from "./CustomConnectorForm"
import { errorText } from "./errorText"
import PluginLibrary from "./PluginLibrary"

type Choice = {
  value: CatalogValue[]
  item?: CatalogItem
  fromProposal?: boolean
}

/** ⚙ Connettori e plugin: libreria, verifica, attiva/disattiva, installa e rimuovi (spec Selezione rapida §5). */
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
  const [choice, setChoice] = useState<Choice>({ value: [] })
  const [replace, setReplace] = useState(false)
  const refresh = () => {
    for (const key of ["connectors", "plugins", "mail", "sources"])
      queryClient.invalidateQueries({ queryKey: [key] })
  }
  const done = () => {
    setChoice({ value: [] })
    refresh()
  }
  const report = (e: unknown) => showErrorToast(errorText(e))
  const picked = choice.value[0]
  const custom =
    picked &&
    (picked.custom ||
      (choice.item?.data as { tipo?: string } | undefined)?.tipo ===
        "personalizzato")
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
        <h3 className="font-semibold">Connettori</h3>
        <p className="text-muted-foreground">
          Email, ricerca web, portali di lavoro e server MCP (posta, calendario,
          documenti…): scegli dalla libreria, compila solo i campi richiesti,
          verifica e salva. Le azioni con effetti partono solo dopo la tua
          conferma; nulla si installa da solo.
        </p>
        <Label htmlFor="aggiungi-connettore">Aggiungi connettore</Label>
        <CatalogPicker
          id="aggiungi-connettore"
          type="connettori"
          systemSearch
          placeholder="Scegli dalla libreria o scrivi un nome…"
          value={choice.value}
          onChange={(value, item) => setChoice({ value, item })}
          onAcceptProposal={(p) =>
            setChoice({
              value: [{ id: null, label: p.label, custom: true }],
              fromProposal: true,
            })
          }
        />
        {custom && (
          <CustomConnectorForm
            key={`${picked.label}-${choice.fromProposal}`}
            admin={admin}
            name={picked.custom ? picked.label : ""}
            fromProposal={choice.fromProposal}
            onDone={done}
          />
        )}
        {!custom && choice.item && (
          <ConnectorSetupCard
            key={choice.item.id}
            item={choice.item}
            onSaved={done}
          />
        )}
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
            <PluginLibrary replace={replace} onInstalled={refresh} />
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
