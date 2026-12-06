// Tabella «Fonti» (R9c): una riga per fonte, errori e eccezioni sotto la riga, gruppo «Lavoro da remoto».
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Fragment, useState } from "react"
import { toast } from "sonner"

import { ApplicationsService, type SourceOut, SourcesService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import DisabledHint from "@/components/Common/DisabledHint"
import { sourceSwitch } from "@/components/Common/disabledReasons"
import Technical from "@/components/Common/Technical"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate } from "@/lib/dates"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import AiReadingSwitch from "./AiReadingSwitch"
import EmailAlertGuide from "./EmailAlertGuide"
import RawDataLinks from "./RawDataLinks"
import { KIND_LABEL } from "./sourceLabels"
import {
  EXCEPTION_KINDS,
  groupSources,
  needsFix,
  rowState,
  tableSummary,
  whenText,
} from "./sourceRows"

const deletable = (s: SourceOut) =>
  !["manual", "email_alert", "adzuna", "jooble"].includes(s.kind)

const nameOf = (s: SourceOut) => s.name || KIND_LABEL[s.kind] || s.kind

export default function SourcesTable({
  profileId,
  sources,
}: {
  profileId: string
  sources: SourceOut[]
}) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [showRemote, setShowRemote] = useState(false)
  const key = [K.sources, profileId]
  const refresh = () => queryClient.invalidateQueries({ queryKey: key })
  const mail = useQuery({
    queryKey: [K.mail],
    queryFn: () => ApplicationsService.listMail().then((r) => r.data),
    meta: { errorToast: false },
  })
  const address = mail.data?.[0]?.address ?? null

  const setStatus = useMutation({
    mutationFn: ({ id, on }: { id: string; on: boolean }) =>
      SourcesService.setSourceStatus({
        path: { source_id: id },
        body: { status: on ? "attiva" : "disattiva" },
      }),
    onMutate: async ({ id, on }) => {
      await queryClient.cancelQueries({ queryKey: key })
      const before = queryClient.getQueryData<SourceOut[]>(key)
      queryClient.setQueryData<SourceOut[]>(key, (all) =>
        all?.map((s) =>
          s.id === id ? { ...s, status: on ? "attiva" : "disattiva" } : s,
        ),
      )
      return { id, was: before?.find((s) => s.id === id)?.status }
    },
    onError: (e, { id }, ctx) => {
      queryClient.setQueryData<SourceOut[]>(key, (all) =>
        all?.map((s) =>
          s.id === id ? { ...s, status: ctx?.was ?? s.status } : s,
        ),
      )
      showErrorToast(errorText(e))
    },
    onSettled: refresh,
  })
  const change = (s: SourceOut, on: boolean) => {
    setStatus.mutate({ id: s.id, on })
    toast(
      `Salvato: ${nameOf(s)} ${on ? "spenta → accesa" : "accesa → spenta"}`,
      {
        action: {
          label: "Annulla",
          onClick: () => setStatus.mutate({ id: s.id, on: !on }),
        },
      },
    )
  }
  const remove = useMutation({
    mutationFn: (id: string) =>
      SourcesService.deleteSource({ path: { source_id: id } }),
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: refresh,
  })
  const relearn = useMutation({
    mutationFn: async (s: SourceOut) => {
      try {
        await SourcesService.relearn({ path: { source_id: s.id }, body: {} })
      } catch (e) {
        const msg = errorText(e)
        if (!msg.includes("token")) throw e
        if (
          await confirm({
            title: "Reimparare il sito?",
            description: msg,
            destructive: false,
            confirmLabel: "Reimpara",
          })
        )
          await SourcesService.relearn({
            path: { source_id: s.id },
            body: { confirmed: true },
          })
      }
    },
    onSuccess: () => showSuccessToast("Sito reimparato"),
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: refresh,
  })

  const { main, remote } = groupSources(sources)
  const remoteOn = remote.filter((s) => s.status !== "disattiva").length

  const row = (s: SourceOut) => {
    const st = rowState(s)
    const sw = sourceSwitch(s)
    const err = needsFix(s) || s.status === "errore"
    const exception = EXCEPTION_KINDS[s.kind]
    const guida = typeof s.config?.guida === "string" ? s.config.guida : ""
    return (
      <Fragment key={s.id}>
        <tr
          className={`border-t border-row-divider ${err ? "bg-destructive/5" : ""}`}
          data-testid={`fonte-${s.kind}`}
        >
          <td className="w-14 px-3 py-2">
            <Switch
              aria-label={`Leggi ${nameOf(s)}`}
              checked={sw.checked}
              disabled={sw.disabled}
              aria-describedby={s.key_missing ? `chiave-${s.id}` : undefined}
              onCheckedChange={(on) => change(s, on)}
            />
          </td>
          <td className="min-w-0 px-3 py-2">
            <div className="flex flex-wrap items-center gap-2 font-medium">
              {nameOf(s)}
              {exception && sw.checked && (
                <Badge tone="warning">Eccezione</Badge>
              )}
            </div>
            <div className="text-[13px] text-muted-foreground">
              {KIND_LABEL[s.kind] ?? "Sito"}
              <Technical> · {s.kind}</Technical>
            </div>
          </td>
          <td className="hidden px-3 py-2 text-[13px] text-foreground-secondary md:table-cell">
            {whenText(s)}
          </td>
          <td className="px-3 py-2 font-mono text-[12px] whitespace-nowrap text-foreground-secondary tabular-nums">
            {s.last_run_at ? formatDate(s.last_run_at) : "mai"}
          </td>
          <td className="px-3 py-2">
            <Badge tone={st.tone} data-source-status={s.status}>
              {st.label}
            </Badge>
          </td>
        </tr>
        {(err || s.key_missing || guida) && (
          <tr className={err ? "bg-destructive/5" : ""}>
            <td />
            <td colSpan={4} className="px-3 pb-3">
              {err && (
                <p className="text-sm text-destructive">
                  {s.last_error || guida || "Questa fonte va sistemata."}
                </p>
              )}
              {!err && guida && (
                <p className="text-sm text-muted-foreground">{guida}</p>
              )}
              {s.key_missing && (
                <span className="flex flex-wrap items-center gap-2">
                  <DisabledHint id={`chiave-${s.id}`} reason={s.key_missing} />
                  <Link
                    to="/settings/$section"
                    params={{ section: "sistema" }}
                    className="text-xs text-primary underline"
                  >
                    Apri Chiavi API
                  </Link>
                </span>
              )}
              {err && (
                <div className="mt-2 flex flex-wrap gap-2">
                  {s.status === "da_aggiornare" && (
                    <Button
                      size="sm"
                      disabled={relearn.isPending}
                      onClick={() => relearn.mutate(s)}
                    >
                      Reimpara
                    </Button>
                  )}
                  {s.status === "da_configurare" && !s.key_missing && (
                    <Button size="sm" variant="outline" asChild>
                      <Link to="/collegamenti">Apri Collegamenti</Link>
                    </Button>
                  )}
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => change(s, false)}
                  >
                    Spegni la fonte
                  </Button>
                </div>
              )}
            </td>
          </tr>
        )}
        {exception && sw.checked && (
          <tr>
            <td />
            <td colSpan={4} className="px-3 pb-3">
              <div className="flex items-center gap-2 text-sm text-warning">
                <span className="min-w-0 flex-1">
                  {exception}. Rischio: il sito può bloccare le letture.
                </span>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => change(s, false)}
                >
                  Spegni
                </Button>
              </div>
            </td>
          </tr>
        )}
        {s.kind === "email_alert" && sw.checked && (
          <tr id="fonti-avvisi">
            <td />
            <td colSpan={4} className="px-3 pb-3">
              <EmailAlertGuide address={address} />
            </td>
          </tr>
        )}
        {s.kind === "recipe_page" && (
          <tr>
            <td />
            <td colSpan={4} className="px-3 pb-3">
              <AiReadingSwitch source={s} onDone={refresh} />
            </td>
          </tr>
        )}
        {deletable(s) && (
          <tr>
            <td />
            <td colSpan={4} className="px-3 pb-2">
              <span className="flex flex-wrap items-center gap-2">
                <Button
                  size="sm"
                  variant="ghost"
                  className="text-destructive"
                  onClick={async () =>
                    (await confirm(`Eliminare la fonte «${nameOf(s)}»?`)) &&
                    remove.mutate(s.id)
                  }
                >
                  Elimina
                </Button>
                <Technical>
                  <RawDataLinks profileId={profileId} sourceId={s.id} />
                </Technical>
              </span>
            </td>
          </tr>
        )}
      </Fragment>
    )
  }

  return (
    <div data-testid="tabella-fonti">
      <div className="overflow-x-auto">
        <table className="w-full table-fixed text-sm">
          <thead className="text-left text-[12px] text-muted-foreground">
            <tr>
              <th className="w-14 px-3 py-2 font-medium">Attiva</th>
              <th className="px-3 py-2 font-medium">Fonte</th>
              <th className="hidden w-64 px-3 py-2 font-medium md:table-cell">
                Quando legge
              </th>
              <th className="w-28 px-3 py-2 font-medium">Ultima lettura</th>
              <th className="w-32 px-3 py-2 font-medium">Stato</th>
            </tr>
          </thead>
          <tbody>
            {main.map(row)}
            {remote.length > 0 && (
              <tr className="border-t border-row-divider">
                <td />
                <td colSpan={3} className="px-3 py-2">
                  <div className="font-medium">Lavoro da remoto</div>
                  <div className="text-[13px] text-muted-foreground">
                    {remote.map(nameOf).join(", ")} · accese {remoteOn} su{" "}
                    {remote.length}
                  </div>
                </td>
                <td className="px-3 py-2">
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-expanded={showRemote}
                    onClick={() => setShowRemote(!showRemote)}
                  >
                    {showRemote ? "Nascondi" : "Mostra"}
                  </Button>
                </td>
              </tr>
            )}
            {showRemote && remote.map(row)}
          </tbody>
        </table>
      </div>
      <p className="border-t border-row-divider px-4 py-2 text-[13px] text-muted-foreground">
        {tableSummary(sources)}
      </p>
    </div>
  )
}

export function SourcesSkeleton() {
  return (
    <div className="flex flex-col gap-2 p-4" data-testid="fonti-caricamento">
      {["a", "b", "c", "d"].map((k) => (
        <Skeleton key={k} className="h-10 w-full" />
      ))}
    </div>
  )
}
