import { useMutation } from "@tanstack/react-query"
import { useRef, useState } from "react"

import { type CatalogItem, PluginsService } from "@/client"
import CatalogPicker from "@/components/Common/CatalogPicker"
import type { CatalogValue } from "@/components/Common/catalogValue"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "./errorText"

/** Libreria dei plugin (spec Selezione rapida §5.4): scarica, controlla l'impronta SHA-256, installa. */
export default function PluginLibrary({
  replace,
  onInstalled,
}: {
  replace: boolean
  onInstalled: () => void
}) {
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [value, setValue] = useState<CatalogValue[]>([])
  const [item, setItem] = useState<CatalogItem>()
  const installing = useRef(false) // blocco sincrono contro il doppio clic (regola 51)
  const install = useMutation({
    mutationFn: (id: string) =>
      PluginsService.installFromLibrary({
        path: { item_id: id },
        query: { replace },
      }),
    onSuccess: () => {
      showSuccessToast("Plugin installato dalla libreria")
      setValue([])
      setItem(undefined)
    },
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: () => {
      installing.current = false
      onInstalled()
    },
  })
  const data = (item?.data ?? {}) as { autore?: string }
  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor="libreria-plugin">Libreria dei plugin</Label>
      <CatalogPicker
        id="libreria-plugin"
        type="plugin"
        systemSearch
        allowCustom={false}
        emptyText="Nessun plugin in libreria"
        placeholder="Scegli un plugin…"
        value={value}
        onChange={(v, it) => {
          setValue(v)
          setItem(it)
        }}
        onAcceptProposal={(p) =>
          showSuccessToast(
            `«${p.label}» è nella tua libreria: scarica il .zip dalla fonte e caricalo qui sotto`,
          )
        }
      />
      {item && (
        <div className="flex flex-wrap items-center gap-2 rounded-md border p-2">
          <span className="flex min-w-0 flex-1 flex-col">
            <b>{item.label}</b>
            {item.description && (
              <span className="text-muted-foreground">{item.description}</span>
            )}
            {data.autore && (
              <span className="text-xs text-muted-foreground">
                Autore: {data.autore}
              </span>
            )}
          </span>
          <Button
            size="sm"
            disabled={install.isPending}
            onClick={() => {
              if (installing.current) return
              installing.current = true
              install.mutate(item.id)
            }}
          >
            {install.isPending ? "Installo…" : "Installa"}
          </Button>
        </div>
      )}
    </div>
  )
}
