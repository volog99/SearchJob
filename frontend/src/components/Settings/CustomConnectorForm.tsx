import { useMutation } from "@tanstack/react-query"
import { useState } from "react"

import { ConnectorsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "./errorText"

/** «Connettore personalizzato»: server MCP con indirizzo o comando a mano. Da una proposta nasce spento. */
export default function CustomConnectorForm({
  admin,
  name = "",
  fromProposal = false,
  onDone,
}: {
  admin: boolean
  name?: string
  fromProposal?: boolean
  onDone: () => void
}) {
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [form, setForm] = useState({
    name,
    transport: "http",
    target: "",
    token: "",
  })
  const command = form.target.split(/\s+/).filter(Boolean)
  const create = useMutation({
    mutationFn: async () => {
      const created = await ConnectorsService.createConnector({
        body: {
          name: form.name,
          transport: form.transport as "http" | "stdio",
          url: form.transport === "http" ? form.target : null,
          command: form.transport === "stdio" ? command : null,
          token: form.token || null,
          enabled: !fromProposal,
        },
      })
      return ConnectorsService.verifyConnector({
        path: { connector_id: created.data?.id ?? "" },
      }).then((r) => r.data)
    },
    onSuccess: (c) => {
      setForm({ name: "", transport: "http", target: "", token: "" })
      onDone() // solo dopo un salvataggio riuscito: con un errore il modulo resta aperto
      if (c?.status === "ok")
        showSuccessToast(
          fromProposal
            ? `Connettore aggiunto spento: ${c.tools.length} strumenti. Accendilo quando vuoi`
            : `Connettore collegato: ${c.tools.length} strumenti`,
        )
      else
        showErrorToast(`Collegato ma non raggiungibile: ${c?.last_error ?? ""}`)
    },
    onError: (e) => showErrorToast(errorText(e)),
  })
  const stdio = form.transport === "stdio"
  return (
    <div className="flex flex-col gap-3 rounded-md border p-3">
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
      <Label htmlFor="conn-target">{stdio ? "Comando" : "Indirizzo"}</Label>
      <Input
        id="conn-target"
        placeholder={
          stdio
            ? "npx -y @modelcontextprotocol/server-filesystem /percorso"
            : "https://esempio.it/mcp"
        }
        value={form.target}
        onChange={(e) => setForm({ ...form, target: e.target.value })}
      />
      {stdio && command.length > 0 && (
        <p className="break-all font-mono text-xs">
          Comando completo: {command.join(" ")}
        </p>
      )}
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
    </div>
  )
}
