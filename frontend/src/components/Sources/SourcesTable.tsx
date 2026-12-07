// Tabella «Fonti» (R9c): una riga per fonte, errori e eccezioni sotto la riga, gruppo «Lavoro da remoto».
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { EllipsisVertical } from "lucide-react"
import { Fragment, useState } from "react"
import { toast } from "sonner"

import {
  ApplicationsService,
  type LearnOut,
  ProfileDataService,
  type SourceOut,
  SourcesService,
} from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import DisabledHint from "@/components/Common/DisabledHint"
import { sourceSwitch } from "@/components/Common/disabledReasons"
import Technical from "@/components/Common/Technical"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import useCustomToast from "@/hooks/useCustomToast"
import useExpert from "@/hooks/useExpert"
import { formatDate } from "@/lib/dates"
import { errorText } from "@/lib/errorText"
import { K, profileKey } from "@/lib/queryKeys"
import AiReadingSwitch from "./AiReadingSwitch"
import EmailAlertGuide from "./EmailAlertGuide"
import LearnDialog from "./Learn/LearnDialog"
import LearnRowInfo from "./Learn/LearnRowInfo"
import {
  learningBySource,
  useProfileLearning,
} from "./Learn/useProfileLearning"
import RawDataLinks, { useRawData } from "./RawDataLinks"
import { KIND_LABEL } from "./sourceLabels"
import {
  descriptionOf,
  discardsSentence,
  EXCEPTION_KINDS,
  exceptionText,
  groupSources,
  needsFix,
  robotsText,
  rowState,
  streakText,
  whenText,
} from "./sourceRows"

const deletable = (s: SourceOut) =>
  !["manual", "email_alert", "adzuna", "jooble"].includes(s.kind)

const nameOf = (s: SourceOut) => s.name || KIND_LABEL[s.kind] || s.kind

const broken = (s: SourceOut) => needsFix(s) || s.status === "errore"

type Change = {
  id: string
  name: string
  on: boolean
  /** Stato mostrato subito, prima della risposta del server. */
  show: string
  /** Stato di prima: torna se il server rifiuta, e con «Annulla». */
  was: string
  undo?: boolean
  /** Prima accensione di un sito che vieta la lettura: l'utente ha accettato il rischio. */
  accept?: boolean
}

export default function SourcesTable({
  profileId,
  sources,
}: {
  profileId: string
  sources: SourceOut[]
}) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const expert = useExpert()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { main, remote } = groupSources(sources)
  const [showRemote, setShowRemote] = useState(() => remote.some(broken))
  const [learnFor, setLearnFor] = useState<{
    source: SourceOut
    intent: "follow" | "start"
  } | null>(null)
  const learning = learningBySource(useProfileLearning(profileId).data)
  const key = [K.sources, profileId]
  const refresh = () => queryClient.invalidateQueries({ queryKey: key })
  const mail = useQuery({
    queryKey: [K.mail],
    queryFn: () => ApplicationsService.listMail().then((r) => r.data),
    meta: { errorToast: false },
  })
  const counts = useQuery({
    queryKey: [K.sources, profileId, "counts"],
    queryFn: () =>
      SourcesService.sourceCounts({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    meta: { errorToast: false },
  })
  const prefs = useQuery({
    queryKey: profileKey(profileId, "preferences"),
    queryFn: () =>
      ProfileDataService.dataGetPreferences({
        path: { profile_id: profileId },
      }).then((r) => r.data),
    enabled: remote.length > 0,
    meta: { errorToast: false },
  })
  const roles = (prefs.data?.roles_wanted ?? []).filter(Boolean)
  const raw = useRawData(expert ? profileId : "")
  const address = mail.data?.[0]?.address ?? null
  const hasMail = mail.data ? mail.data.length > 0 : undefined

  const setStatus = useMutation({
    mutationFn: (c: Change) =>
      SourcesService.setSourceStatus({
        path: { source_id: c.id },
        body: {
          status: c.on ? "attiva" : "disattiva",
          accept_exception: c.accept || undefined,
        },
      }),
    onMutate: async (c) => {
      await queryClient.cancelQueries({ queryKey: key })
      queryClient.setQueryData<SourceOut[]>(key, (all) =>
        all?.map((s) => (s.id === c.id ? { ...s, status: c.show } : s)),
      )
    },
    onError: (e, c) => {
      queryClient.setQueryData<SourceOut[]>(key, (all) =>
        all?.map((s) => (s.id === c.id ? { ...s, status: c.was } : s)),
      )
      showErrorToast(errorText(e))
    },
    onSuccess: (_, c) => {
      if (c.undo) return
      toast(
        `Salvato: ${c.name} ${c.on ? "spenta → accesa" : "accesa → spenta"}`,
        {
          action: {
            label: "Annulla",
            onClick: () =>
              setStatus.mutate({
                ...c,
                on: !c.on,
                show: c.was,
                was: c.show,
                undo: true,
              }),
          },
        },
      )
    },
    onSettled: refresh,
  })
  const change = (s: SourceOut, on: boolean) => {
    // l'interruttore è la scelta; il rischio sta scritto accanto, sempre (decisione del 06/12/2026)
    const first = on && Boolean(EXCEPTION_KINDS[s.kind]) && !s.exception
    setStatus.mutate({
      id: s.id,
      name: nameOf(s),
      on,
      show: on ? "attiva" : "disattiva",
      was: s.status,
      accept: first,
    })
  }
  const revoke = useMutation({
    mutationFn: (id: string) =>
      SourcesService.setSourceStatus({
        path: { source_id: id },
        body: { accept_exception: false },
      }),
    onSuccess: () => showSuccessToast("Eccezione revocata: la fonte è spenta"),
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: refresh,
  })
  const remove = useMutation({
    mutationFn: (id: string) =>
      SourcesService.deleteSource({ path: { source_id: id } }),
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: refresh,
  })
  const remoteOn = remote.filter((s) => s.status !== "disattiva").length
  const remoteBroken = remote.filter(broken).length

  const row = (s: SourceOut) => {
    const st = rowState(s, { mail: hasMail })
    const sw = sourceSwitch(s)
    const err = broken(s)
    const exception = EXCEPTION_KINDS[s.kind]
    const guida = typeof s.config?.guida === "string" ? s.config.guida : ""
    const streak = streakText(s)
    const desc = descriptionOf(s)
    const toConnections =
      (s.status === "da_configurare" || s.status === "in_attesa_chiave") &&
      !s.key_missing
    const hasRaw = expert && raw.data?.some((r) => r.source_id === s.id)
    return (
      <Fragment key={s.id}>
        <tr
          className={`h-11 border-t border-row-divider ${err ? "bg-destructive/5" : ""}`}
          data-testid={`fonte-${s.kind}`}
        >
          <td className="px-3 py-1">
            <Switch
              aria-label={`Leggi ${nameOf(s)}`}
              checked={sw.checked}
              disabled={sw.disabled}
              aria-describedby={s.key_missing ? `chiave-${s.id}` : undefined}
              onCheckedChange={(on) => change(s, on)}
            />
          </td>
          <td className="min-w-0 px-3 py-1">
            <div className="flex min-w-0 items-center gap-2 leading-5 font-medium">
              <span className="truncate">{nameOf(s)}</span>
              {exception && sw.checked && (
                <Badge tone="warning">Eccezione</Badge>
              )}
            </div>
            {(desc || expert) && (
              <div className="truncate text-[13px] leading-4 text-muted-foreground">
                {desc}
                <Technical>
                  {desc ? " · " : ""}
                  {s.kind}
                </Technical>
              </div>
            )}
            {s.robots && (
              <div
                className="text-[13px] leading-4 text-muted-foreground"
                data-testid="robots-fonte"
              >
                {robotsText(s.robots)}
              </div>
            )}
          </td>
          <td className="hidden px-3 py-1 text-[13px] text-foreground-secondary md:table-cell">
            <span className="line-clamp-2">{whenText(s)}</span>
          </td>
          <td className="px-3 py-1 font-mono text-[12px] whitespace-nowrap text-foreground-secondary tabular-nums">
            {s.last_run_at ? (
              <>
                {formatDate(s.last_run_at)}
                {counts.data ? ` · ${counts.data[s.id] ?? 0}` : ""}
              </>
            ) : (
              <span className="text-muted-foreground/60" title="Mai letta">
                —
              </span>
            )}
          </td>
          <td className="px-3 py-1">
            <Badge tone={st.tone} data-source-status={s.status}>
              {st.label}
            </Badge>
          </td>
          <td className="px-1 py-1 text-right">
            {deletable(s) && (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={`Altre azioni per ${nameOf(s)}`}
                  >
                    <EllipsisVertical />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem
                    variant="destructive"
                    onSelect={async () =>
                      (await confirm(`Eliminare la fonte «${nameOf(s)}»?`)) &&
                      remove.mutate(s.id)
                    }
                  >
                    Elimina
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            )}
          </td>
        </tr>
        {(err || s.key_missing || guida || streak) && (
          <tr className={err ? "bg-destructive/5" : ""}>
            <td />
            <td colSpan={5} className="px-3 pb-2">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span className="min-w-0 flex-1 text-sm">
                  {err ? (
                    <span className="text-destructive">
                      {s.last_error || guida || "Questa fonte va sistemata."}
                    </span>
                  ) : (
                    guida && (
                      <span className="text-muted-foreground">{guida}</span>
                    )
                  )}
                  {streak && (
                    <span
                      className={`${err ? "ml-2 " : ""}text-muted-foreground`}
                      data-testid="errori-di-fila"
                    >
                      {err ? "· " : ""}
                      {streak}
                    </span>
                  )}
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
                </span>
                {err && (
                  <span className="flex shrink-0 gap-2">
                    {s.status === "da_aggiornare" && (
                      <Button
                        size="sm"
                        onClick={() =>
                          setLearnFor({ source: s, intent: "start" })
                        }
                      >
                        Reimpara
                      </Button>
                    )}
                    {toConnections && (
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
                  </span>
                )}
              </div>
            </td>
          </tr>
        )}
        {learning.get(s.id) && (
          <tr>
            <td />
            <td colSpan={5} className="px-3 pb-2">
              <LearnRowInfo
                learn={learning.get(s.id) as LearnOut}
                name={nameOf(s)}
                onOpen={() => setLearnFor({ source: s, intent: "follow" })}
              />
            </td>
          </tr>
        )}
        {exception && (
          <tr>
            <td />
            <td colSpan={5} className="px-3 pb-2">
              <div className="flex items-center gap-2 text-sm text-warning">
                <span className="min-w-0 flex-1" data-testid="eccezione-fonte">
                  {exceptionText(
                    s,
                    s.exception ? formatDate(s.exception.accepted_at) : null,
                  )}
                </span>
                {sw.checked && (
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => change(s, false)}
                  >
                    Spegni
                  </Button>
                )}
                {s.exception && (
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={revoke.isPending}
                    onClick={() => revoke.mutate(s.id)}
                  >
                    Revoca l'eccezione
                  </Button>
                )}
              </div>
            </td>
          </tr>
        )}
        {s.kind === "email_alert" && sw.checked && (
          <tr id="fonti-avvisi">
            <td />
            <td colSpan={5} className="px-3 pb-3">
              <EmailAlertGuide address={address} />
            </td>
          </tr>
        )}
        {s.kind === "recipe_page" && (
          <tr>
            <td />
            <td colSpan={5} className="px-3 pb-3">
              <AiReadingSwitch source={s} onDone={refresh} />
            </td>
          </tr>
        )}
        {hasRaw && (
          <tr>
            <td />
            <td colSpan={5} className="px-3 pb-2">
              <RawDataLinks profileId={profileId} sourceId={s.id} />
            </td>
          </tr>
        )}
      </Fragment>
    )
  }

  return (
    <div
      data-testid="tabella-fonti"
      className="max-h-[calc(100dvh-16rem)] min-h-64 overflow-auto"
    >
      <table className="w-full table-fixed text-sm">
        <thead className="sticky top-0 z-[1] bg-[var(--zt,var(--card))] text-left text-[12px] text-muted-foreground">
          <tr>
            <th className="w-14 px-3 py-2 font-medium">Attiva</th>
            <th className="px-3 py-2 font-medium">Fonte</th>
            <th className="hidden w-56 px-3 py-2 font-medium md:table-cell">
              Quando legge
            </th>
            <th className="w-36 px-3 py-2 font-medium">Ultima lettura</th>
            <th className="w-36 px-3 py-2 font-medium">Stato</th>
            <th className="w-11">
              <span className="sr-only">Altre azioni</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {main.map(row)}
          {remote.length > 0 && (
            <tr className="h-11 border-t border-row-divider">
              <td />
              <td colSpan={3} className="min-w-0 px-3 py-1">
                <div className="flex items-center gap-2 leading-5 font-medium">
                  Lavoro da remoto
                  {remoteBroken > 0 && (
                    <Badge tone="destructive">
                      {remoteBroken} da sistemare
                    </Badge>
                  )}
                </div>
                <div className="truncate text-[13px] leading-4 text-muted-foreground">
                  accese {remoteOn} su {remote.length} ·{" "}
                  {remote.map(nameOf).join(", ")}
                </div>
              </td>
              <td colSpan={2} className="px-1 py-1 text-right">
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
          {remote.length > 0 && (
            <tr>
              <td />
              <td colSpan={5} className="px-3 pb-2">
                <p
                  className="text-[13px] leading-5 text-muted-foreground"
                  data-testid="scarti-remoti"
                >
                  {discardsSentence(remote, roles)}
                </p>
              </td>
            </tr>
          )}
          {showRemote && remote.map(row)}
        </tbody>
      </table>
      {learnFor && (
        <LearnDialog
          open
          intent={learnFor.intent}
          target={{
            id: learnFor.source.id,
            name: nameOf(learnFor.source),
            url: String(learnFor.source.config?.url ?? ""),
          }}
          onOpenChange={(o) => !o && setLearnFor(null)}
        />
      )}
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
