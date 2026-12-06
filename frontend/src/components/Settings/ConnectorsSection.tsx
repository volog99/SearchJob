import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { type CatalogItem, ConnectorsService } from "@/client"
import Box from "@/components/Box/Box"
import CatalogPicker from "@/components/Common/CatalogPicker"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { catalogQuery } from "@/components/Common/catalogQuery"
import type { CatalogValue } from "@/components/Common/catalogValue"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import useAuth from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import ConnectorSetupCard from "./ConnectorSetupCard"
import CustomConnectorForm from "./CustomConnectorForm"
import { errorText } from "./errorText"

type Choice = {
  value: CatalogValue[]
  item?: CatalogItem
  fromProposal?: boolean
}

/** Connettori: libreria, verifica, attiva/disattiva e rimuovi (spec Selezione rapida §5). */
export default function ConnectorsSection() {
  const confirm = useConfirm()
  const { user } = useAuth()
  const admin = Boolean(user?.is_superuser)
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const connectors = useQuery({
    queryKey: [K.connectors],
    queryFn: () => ConnectorsService.listConnectors().then((r) => r.data),
    meta: { errorToast: false }, // l'errore si vede nel riquadro
  })
  // stessa chiave del primo elenco del selettore: nessuna richiesta in più
  const library = useQuery(catalogQuery("connettori")).data
  const [choice, setChoice] = useState<Choice>({ value: [] })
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
    mutationFn: ({ id, enabled }: { id: string; enabled: boolean }) =>
      ConnectorsService.setEnabled({
        path: { connector_id: id },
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
    mutationFn: (id: string) =>
      ConnectorsService.deleteConnector({ path: { connector_id: id } }),
    onError: report,
    onSettled: refresh,
  })
  const list = connectors.data ?? []
  const count = (pred: (status: string) => boolean) =>
    list.filter((c) => pred(c.status)).length
  const ok = count((s) => s === "ok")
  const failed = count((s) => s === "errore")
  const unchecked = list.length - ok - failed
  return (
    <Box
      id="collegamenti-connettori"
      title="Connettori"
      actions={
        list.length > 0 && (
          <span className="text-[13px] text-muted-foreground">
            {ok} collegati
            {unchecked > 0 && ` · ${unchecked} da verificare`} · {failed} in
            errore
          </span>
        )
      }
      bodyClassName="flex flex-col gap-3 p-4 text-sm"
    >
      <p className="text-muted-foreground">
        Email, ricerca web, portali di lavoro e server MCP (posta, calendario,
        documenti…): scegli dalla libreria, compila solo i campi richiesti,
        verifica e salva. Le azioni con effetti partono solo dopo la tua
        conferma; nulla si installa da solo.
      </p>
      <div className="flex items-baseline justify-between gap-2">
        <Label htmlFor="aggiungi-connettore">Aggiungi connettore</Label>
        {library && (
          <span className="text-[13px] text-muted-foreground tabular-nums">
            {library.total} disponibili
          </span>
        )}
      </div>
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
      {connectors.isPending && <Skeleton className="h-5 w-full" />}
      {connectors.isError && (
        <p role="alert" className="text-destructive">
          Non riesco a leggere i connettori.
        </p>
      )}
      {connectors.data && connectors.data.length === 0 && (
        <p data-testid="nessun-connettore" className="text-muted-foreground">
          Nessun connettore: scegline uno dalla libreria qui sopra e premi
          «Collega».
        </p>
      )}
      {list.map((c) => (
        <div
          key={c.id}
          className="flex flex-wrap items-center gap-2 rounded-md border p-2"
        >
          <b>{c.name}</b>
          <Badge variant={c.status === "errore" ? "destructive" : "secondary"}>
            {c.status === "ok"
              ? `${c.tools.length} strumenti`
              : c.status.replace("_", " ")}
          </Badge>
          {c.last_error && (
            <span className="text-destructive">{c.last_error}</span>
          )}
          <span className="ml-auto flex items-center gap-1">
            <Switch
              aria-label={`Attivo ${c.name}`}
              checked={c.enabled}
              onCheckedChange={(on) => toggle.mutate({ id: c.id, enabled: on })}
            />
            Attivo
          </span>
          <Button
            disabled={verify.isPending}
            size="sm"
            variant="outline"
            onClick={() => verify.mutate(c.id)}
          >
            Verifica
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={async () =>
              (await confirm(`Rimuovere «${c.name}»?`)) && remove.mutate(c.id)
            }
          >
            Rimuovi
          </Button>
        </div>
      ))}
    </Box>
  )
}
