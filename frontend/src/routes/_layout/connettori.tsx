import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"

import { ConnectorsService, PluginsService } from "@/client"
import { CommandRunner, ToolRunner } from "@/components/Connectors/Runners"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import useActiveProfile from "@/hooks/useActiveProfile"

export const Route = createFileRoute("/_layout/connettori")({
  component: Connettori,
  head: () => ({ meta: [{ title: "Connettori e plugin - SearchJob" }] }),
})

function Connettori() {
  const { active } = useActiveProfile()
  const queryClient = useQueryClient()
  const connectors = useQuery({
    queryKey: ["connectors"],
    queryFn: () => ConnectorsService.listConnectors().then((r) => r.data),
  })
  const plugins = useQuery({
    queryKey: ["plugins"],
    queryFn: () => PluginsService.listPlugins().then((r) => r.data),
  })
  const link = useMutation({
    mutationFn: (c: { nome: string; url: string }) =>
      ConnectorsService.createConnector({
        body: { name: c.nome, transport: "http", url: c.url },
      }).then((r) =>
        ConnectorsService.verifyConnector({
          path: { connector_id: r.data?.id ?? "" },
        }),
      ),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: ["connectors"] }),
  })
  const trust = useMutation({
    mutationFn: (v: { id: string; tool: string; trusted: boolean }) =>
      ConnectorsService.trustTool({
        path: { connector_id: v.id, tool: v.tool },
        body: { trusted: v.trusted },
      }),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: ["connectors"] }),
  })
  const known = new Set((connectors.data ?? []).map((c) => c.url))
  const proposed = (plugins.data ?? [])
    .filter((p) => p.enabled)
    .flatMap((p) => p.connectors as { nome: string; url: string }[])
    .filter((c) => !known.has(c.url))
  const empty = !connectors.data?.length && !plugins.data?.length
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold">Connettori e plugin</h1>
        <p className="text-sm text-muted-foreground">
          Usa gli strumenti dei servizi collegati e i comandi dei plugin. Si
          collegano e si installano in{" "}
          <Link
            to="/settings/$section"
            params={{ section: "connettori" }}
            className="underline"
          >
            Impostazioni › Connettori e plugin
          </Link>
          .
        </p>
      </div>
      {empty && (
        <p className="text-sm">
          Nessun connettore o plugin: aggiungili in Impostazioni → «Connettori e
          plugin».
        </p>
      )}
      {(connectors.data ?? []).map((c) => (
        <Card key={c.id}>
          <CardContent className="flex flex-col gap-3">
            <div className="flex items-center gap-2">
              <h2 className="font-semibold">{c.name}</h2>
              <Badge variant={c.status === "ok" ? "secondary" : "destructive"}>
                {c.enabled ? c.status : "disattivato"}
              </Badge>
            </div>
            {c.last_error && (
              <p className="text-sm text-destructive">{c.last_error}</p>
            )}
            {c.enabled &&
              (c.tools as { name: string }[]).map((t) => (
                <ToolRunner
                  key={t.name}
                  connectorId={c.id}
                  tool={t}
                  trusted={(c.trusted_tools ?? []).includes(t.name)}
                  onTrust={(trusted) =>
                    trust.mutate({ id: c.id, tool: t.name, trusted })
                  }
                />
              ))}
          </CardContent>
        </Card>
      ))}
      {proposed.map((c) => (
        <div key={c.url} className="flex items-center gap-2 text-sm">
          Proposto da un plugin: <b>{c.nome}</b> ({c.url})
          <Button size="sm" variant="outline" onClick={() => link.mutate(c)}>
            Collega
          </Button>
        </div>
      ))}
      {(plugins.data ?? [])
        .filter((p) => p.enabled)
        .map((p) => (
          <Card key={p.id}>
            <CardContent className="flex flex-col gap-3">
              <h2 className="font-semibold">
                Plugin {p.name}{" "}
                <span className="text-sm font-normal">v{p.version}</span>
              </h2>
              {p.description && (
                <p className="text-sm text-muted-foreground">{p.description}</p>
              )}
              {active &&
                (p.commands as { id: string }[]).map((cmd) => (
                  <CommandRunner
                    key={cmd.id}
                    profileId={active.id ?? ""}
                    pluginId={p.id}
                    command={cmd}
                  />
                ))}
            </CardContent>
          </Card>
        ))}
    </div>
  )
}
