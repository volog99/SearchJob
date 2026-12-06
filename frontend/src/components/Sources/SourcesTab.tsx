// Linguetta «Fonti» di Annunci (spec Fase 10 §10.1, grafica 2026-11-10 §6): Cerca, Da sistemare, Attive,
// Proposte. Ogni riga: interruttore, nome, stato come badge, ultimo giro in mono.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"

import { type Source, SourcesService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import DisabledHint from "@/components/Common/DisabledHint"
import { sourceSwitch } from "@/components/Common/disabledReasons"
import EmptyState from "@/components/Common/EmptyState"
import Technical from "@/components/Common/Technical"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Switch } from "@/components/ui/switch"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate } from "@/lib/dates"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import AiReadingSwitch from "./AiReadingSwitch"
import FindSources from "./FindSources"
import ProposalRow from "./ProposalRow"
import RawDataLinks from "./RawDataLinks"
import SourceStatusBadge from "./SourceStatusBadge"
import { KIND_LABEL, NEEDS_FIX } from "./sourceLabels"
import UserSitesCard from "./UserSitesCard"

const LastRun = ({ iso }: { iso?: string | null }) => (
  <span className="font-mono text-[12px] text-foreground-secondary tabular-nums">
    {iso ? formatDate(iso) : "mai"}
  </span>
)

export function useSources(profileId: string) {
  return useQuery({
    queryKey: [K.sources, profileId],
    queryFn: () =>
      SourcesService.listSources({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(profileId),
  })
}

export default function SourcesTab({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const sources = useSources(profileId)
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: [K.sources, profileId] })
  const toggle = useMutation({
    mutationFn: ({ id, on }: { id: string; on: boolean }) =>
      SourcesService.setSourceStatus({
        path: { source_id: id },
        body: { status: on ? "attiva" : "disattiva" },
      }),
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: refresh,
  })
  const remove = useMutation({
    mutationFn: (id: string) =>
      SourcesService.deleteSource({ path: { source_id: id } }),
    onSettled: refresh,
  })
  const relearn = useMutation({
    mutationFn: async (s: Source) => {
      try {
        await SourcesService.relearn({
          path: { source_id: s.id ?? "" },
          body: {},
        })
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
            path: { source_id: s.id ?? "" },
            body: { confirmed: true },
          })
      }
    },
    onSuccess: () => showSuccessToast("Sito reimparato"),
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: refresh,
  })
  const stopAi = useMutation({
    mutationFn: (id: string) =>
      SourcesService.setSourceStatus({
        path: { source_id: id },
        body: { status: "disattiva" },
      }),
    onSettled: refresh,
  })
  const all = sources.data ?? []
  const fix = all.filter((s) => NEEDS_FIX.has(s.status ?? ""))
  const proposals = all.filter((s) => s.status === "proposta")
  const active = all.filter(
    (s) => !NEEDS_FIX.has(s.status ?? "") && s.status !== "proposta",
  )
  const name = (s: Source) => s.name || KIND_LABEL[s.kind] || s.kind
  return (
    <div className="flex flex-col gap-5" data-testid="scheda-fonti">
      <FindSources key={profileId} profileId={profileId} />
      <UserSitesCard profileId={profileId} />
      {fix.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Da sistemare</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="flex flex-col">
              {fix.map((s) => (
                <li
                  key={s.id}
                  className="flex flex-wrap items-center gap-3 border-t border-row-divider py-3 text-sm"
                >
                  <span className="min-w-60 flex-1">
                    <span className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">{name(s)}</span>
                      <SourceStatusBadge status={s.status} />
                      <LastRun iso={s.last_run_at} />
                    </span>
                    <span className="block text-[13px] text-muted-foreground">
                      {s.last_error ||
                        (typeof s.config?.guida === "string"
                          ? s.config.guida
                          : "")}
                    </span>
                  </span>
                  {s.status === "da_aggiornare" && (
                    <>
                      <Button
                        size="sm"
                        disabled={relearn.isPending}
                        onClick={() => relearn.mutate(s)}
                      >
                        Reimpara
                      </Button>
                      <Button
                        disabled={stopAi.isPending}
                        size="sm"
                        variant="outline"
                        onClick={() => stopAi.mutate(s.id ?? "")}
                      >
                        Smetti di leggerlo
                      </Button>
                    </>
                  )}
                  {(s.status === "in_attesa_chiave" ||
                    s.status === "da_configurare") && (
                    <Button size="sm" variant="outline" asChild>
                      {s.key_missing ? (
                        <Link
                          to="/settings/$section"
                          params={{ section: "sistema" }}
                        >
                          Apri Chiavi API
                        </Link>
                      ) : (
                        <Link to="/collegamenti">Apri Collegamenti</Link>
                      )}
                    </Button>
                  )}
                  {s.kind === "recipe_page" && (
                    <AiReadingSwitch source={s} onDone={refresh} />
                  )}
                  <Technical>
                    <RawDataLinks profileId={profileId} sourceId={s.id ?? ""} />
                  </Technical>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}
      <Card>
        <CardHeader>
          <CardTitle>Fonti attive</CardTitle>
        </CardHeader>
        <CardContent>
          {active.length === 0 ? (
            <EmptyState
              title="Nessuna fonte attiva."
              description="Cerca nuove fonti qui sopra o attiva una proposta."
            />
          ) : (
            <ul className="flex flex-col">
              {active.map((s) => (
                <li
                  key={s.id}
                  className="flex flex-wrap items-center gap-3 border-t border-row-divider py-3 text-sm"
                >
                  <Switch
                    aria-label={`Leggi ${name(s)}`}
                    checked={sourceSwitch(s).checked}
                    disabled={sourceSwitch(s).disabled}
                    aria-describedby={
                      s.key_missing ? `chiave-${s.id}` : undefined
                    }
                    onCheckedChange={(on) =>
                      toggle.mutate({ id: s.id ?? "", on })
                    }
                  />
                  <span className="min-w-60 flex-1">
                    <span className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">{name(s)}</span>
                      <SourceStatusBadge status={s.status} />
                    </span>
                    <span className="block text-[13px] text-muted-foreground">
                      {KIND_LABEL[s.kind] ?? "Sito"} · letta{" "}
                      <LastRun iso={s.last_run_at} />
                      <Technical> · {s.kind}</Technical>
                    </span>
                    {s.key_missing && (
                      <span className="flex flex-wrap items-center gap-2">
                        <DisabledHint
                          id={`chiave-${s.id}`}
                          reason={s.key_missing}
                        />
                        <Link
                          to="/settings/$section"
                          params={{ section: "sistema" }}
                          className="text-xs text-primary underline"
                        >
                          Apri Chiavi API
                        </Link>
                      </span>
                    )}
                    {typeof s.config?.guida === "string" && (
                      <span className="block text-muted-foreground">
                        {s.config.guida}
                      </span>
                    )}
                  </span>
                  {s.kind !== "manual" &&
                    !["email_alert", "adzuna", "jooble"].includes(s.kind) && (
                      <Button
                        size="sm"
                        variant="ghost"
                        className="text-destructive"
                        onClick={async () =>
                          (await confirm(`Eliminare la fonte «${name(s)}»?`)) &&
                          remove.mutate(s.id ?? "")
                        }
                      >
                        Elimina
                      </Button>
                    )}
                  {s.kind === "recipe_page" && (
                    <AiReadingSwitch source={s} onDone={refresh} indent />
                  )}
                  <Technical>
                    <RawDataLinks profileId={profileId} sourceId={s.id ?? ""} />
                  </Technical>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Proposte da confermare</CardTitle>
        </CardHeader>
        <CardContent>
          {proposals.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Nessuna proposta: premi «Cerca nuove fonti».
            </p>
          ) : (
            <ul className="flex flex-col" data-testid="proposte-fonti">
              {proposals.map((s) => (
                <ProposalRow
                  key={s.id}
                  source={s}
                  profileId={profileId}
                  onDone={refresh}
                />
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
