import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { PluginsService } from "@/client"
import Box from "@/components/Box/Box"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import FilePicker from "@/components/Common/FilePicker"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import useAuth from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { errorText } from "./errorText"
import PluginLibrary from "./PluginLibrary"

/** Plugin: ruoli AI e comandi pronti, installati dall'amministratore (spec Selezione rapida §5). */
export default function PluginsSection() {
  const confirm = useConfirm()
  const { user } = useAuth()
  const admin = Boolean(user?.is_superuser)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const plugins = useQuery({
    queryKey: [K.plugins],
    queryFn: () => PluginsService.listPlugins().then((r) => r.data),
  })
  const [replace, setReplace] = useState(false)
  const refresh = () => {
    for (const key of ["connectors", "plugins", "mail", "sources"])
      queryClient.invalidateQueries({ queryKey: [key] })
  }
  const report = (e: unknown) => showErrorToast(errorText(e))
  const toggle = useMutation({
    mutationFn: ({ id, enabled }: { id: string; enabled: boolean }) =>
      PluginsService.setEnabled({ path: { plugin_id: id }, body: { enabled } }),
    onError: report,
    onSettled: refresh,
  })
  const remove = useMutation({
    mutationFn: (id: string) =>
      PluginsService.deletePlugin({ path: { plugin_id: id } }),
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
    <Box
      id="collegamenti-plugin"
      title="Plugin"
      bodyClassName="flex flex-col gap-3 p-4 text-sm"
    >
      <p className="text-muted-foreground">
        I plugin aggiungono ruoli AI e comandi pronti; non eseguono codice. Li
        installa l'amministratore.
      </p>
      {admin && (
        <>
          <PluginLibrary replace={replace} onInstalled={refresh} />
          <Label htmlFor="plugin-file">Installa plugin (.zip)</Label>
          <FilePicker
            id="plugin-file"
            accept=".zip"
            onFile={(file) => install.mutate(file)}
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
              <span className="ml-auto flex items-center gap-1">
                <Switch
                  aria-label={`Attivo ${p.name}`}
                  checked={p.enabled}
                  onCheckedChange={(on) =>
                    toggle.mutate({ id: p.id, enabled: on })
                  }
                />
                Attivo
              </span>
              <Button
                size="sm"
                variant="ghost"
                onClick={async () =>
                  (await confirm(`Rimuovere il plugin «${p.name}»?`)) &&
                  remove.mutate(p.id)
                }
              >
                Rimuovi
              </Button>
            </>
          )}
        </div>
      ))}
    </Box>
  )
}
