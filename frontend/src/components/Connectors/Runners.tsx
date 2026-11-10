import { useMutation } from "@tanstack/react-query"
import { useState } from "react"

import { ConnectorsService, PluginsService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"

type Prop = { type?: string; description?: string; enum?: string[] }
type Tool = {
  name: string
  description?: string
  read_only?: boolean
  input_schema?: { properties?: Record<string, Prop>; required?: string[] }
}

function errorText(e: unknown) {
  return (
    (e as { body?: { detail?: string } })?.body?.detail ??
    "Operazione non riuscita"
  )
}

function convert(value: string, prop: Prop): unknown {
  if (prop.type === "number" || prop.type === "integer") return Number(value)
  if (prop.type === "boolean") return value === "true"
  if (prop.type === "object" || prop.type === "array") {
    try {
      return JSON.parse(value)
    } catch {
      return value
    }
  }
  return value
}

/** Prova uno strumento di un connettore, con un modulo generato dal suo schema. */
export function ToolRunner({
  connectorId,
  tool,
  trusted = false,
  onTrust,
}: {
  connectorId: string
  tool: Tool
  trusted?: boolean
  onTrust?: (trusted: boolean) => void
}) {
  const confirm = useConfirm()
  const props = tool.input_schema?.properties ?? {}
  const [values, setValues] = useState<Record<string, string>>({})
  const run = useMutation({
    meta: { errorToast: false }, // errore mostrato sotto lo strumento
    mutationFn: () =>
      ConnectorsService.callTool({
        path: { connector_id: connectorId, tool: tool.name },
        body: {
          args: Object.fromEntries(
            Object.entries(values)
              .filter(([, v]) => v !== "")
              .map(([k, v]) => [k, convert(v, props[k] ?? {})]),
          ),
        },
      }).then((r) => r.data as { text: string; is_error: boolean }),
  })
  return (
    <div className="flex flex-col gap-2 rounded-md border p-3 text-sm">
      <div className="flex items-center gap-2">
        <b>{tool.name}</b>
        <Badge variant={tool.read_only ? "secondary" : "destructive"}>
          {tool.read_only ? "sola lettura" : "con effetti"}
        </Badge>
      </div>
      {tool.description && (
        <p className="text-muted-foreground">{tool.description}</p>
      )}
      {tool.read_only && onTrust && (
        <label className="flex items-center gap-2 text-xs">
          <input
            type="checkbox"
            checked={trusted}
            onChange={(e) => onTrust(e.target.checked)}
          />
          L'assistente può usarlo senza chiedere (solo se ti fidi del servizio)
        </label>
      )}
      {Object.entries(props).map(([key, prop]) => (
        <div key={key} className="flex flex-col gap-1">
          <Label htmlFor={`${tool.name}-${key}`}>
            {key}
            {tool.input_schema?.required?.includes(key) ? " *" : ""}
          </Label>
          {prop.enum ? (
            <select
              id={`${tool.name}-${key}`}
              className="h-9 rounded-md border bg-transparent px-2"
              value={values[key] ?? ""}
              onChange={(e) => setValues({ ...values, [key]: e.target.value })}
            >
              <option value="" />
              {prop.enum.map((o) => (
                <option key={o}>{o}</option>
              ))}
            </select>
          ) : (
            <Input
              id={`${tool.name}-${key}`}
              placeholder={
                prop.type === "object" || prop.type === "array"
                  ? "JSON"
                  : (prop.description ?? prop.type ?? "")
              }
              value={values[key] ?? ""}
              onChange={(e) => setValues({ ...values, [key]: e.target.value })}
            />
          )}
        </div>
      ))}
      <Button
        size="sm"
        className="self-start"
        disabled={run.isPending}
        onClick={async () => {
          if (
            !tool.read_only &&
            !(await confirm(
              `«${tool.name}» ha effetti reali sul servizio collegato. Procedere?`,
            ))
          )
            return
          run.mutate()
        }}
      >
        {tool.read_only ? "Prova" : "Esegui"}
      </Button>
      {run.isError && (
        <p className="text-destructive">{errorText(run.error)}</p>
      )}
      {run.data && (
        <pre
          className={`max-h-64 overflow-auto whitespace-pre-wrap rounded bg-muted p-2 ${run.data.is_error ? "text-destructive" : ""}`}
          data-testid="risultato-strumento"
        >
          {run.data.text}
        </pre>
      )}
    </div>
  )
}

type Command = {
  id: string
  titolo?: string
  campi?: { nome: string; etichetta?: string; tipo?: string }[]
}

/** Esegue un comando di un plugin per il profilo attivo. */
export function CommandRunner({
  profileId,
  pluginId,
  command,
}: {
  profileId: string
  pluginId: string
  command: Command
}) {
  const [values, setValues] = useState<Record<string, string>>({})
  const run = useMutation({
    meta: { errorToast: false }, // errore mostrato sotto il comando
    mutationFn: () =>
      PluginsService.runPluginCommand({
        path: {
          profile_id: profileId,
          plugin_id: pluginId,
          command_id: command.id,
        },
        body: { inputs: values },
      }).then((r) => r.data),
  })
  return (
    <div className="flex flex-col gap-2 rounded-md border p-3 text-sm">
      <b>{command.titolo ?? command.id}</b>
      {(command.campi ?? []).map((f) => (
        <div key={f.nome} className="flex flex-col gap-1">
          <Label htmlFor={`${command.id}-${f.nome}`}>
            {f.etichetta ?? f.nome}
          </Label>
          {f.tipo === "testo_lungo" ? (
            <textarea
              id={`${command.id}-${f.nome}`}
              className="min-h-24 rounded-md border bg-transparent p-2"
              value={values[f.nome] ?? ""}
              onChange={(e) =>
                setValues({ ...values, [f.nome]: e.target.value })
              }
            />
          ) : (
            <Input
              id={`${command.id}-${f.nome}`}
              value={values[f.nome] ?? ""}
              onChange={(e) =>
                setValues({ ...values, [f.nome]: e.target.value })
              }
            />
          )}
        </div>
      ))}
      <Button
        size="sm"
        className="self-start"
        disabled={run.isPending}
        onClick={() => run.mutate()}
      >
        {run.isPending ? "Eseguo…" : "Esegui"}
      </Button>
      {run.isError && (
        <p className="text-destructive">{errorText(run.error)}</p>
      )}
      {run.data && (
        <pre className="max-h-64 overflow-auto whitespace-pre-wrap rounded bg-muted p-2">
          {JSON.stringify(run.data, null, 2)}
        </pre>
      )}
      <p className="text-xs text-muted-foreground">
        Risultato generato dall'AI: controllalo prima di usarlo.
      </p>
    </div>
  )
}
