// Scheda «Concorsi» della pagina Annunci (spec funzioni prima del collaudo §2.8, T9): i bandi di inPA e della Gazzetta
// Ufficiale con i requisiti confrontati sul PC. «Segui» salva l'annuncio: la scadenza entra negli avvisi e nel
// calendario. Ogni errore resta sulla sua riga.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { CalendarPlus } from "lucide-react"
import { useRef, useState } from "react"

import {
  CalendarService,
  ConcorsiService,
  type ConcorsoRow,
  JobsService,
} from "@/client"
import { costOf, useAiReady } from "@/components/Common/AiCost"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import DisabledHint from "@/components/Common/DisabledHint"
import QueryState from "@/components/Common/QueryState"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { romeDay } from "@/lib/dates"
import { saveBlob } from "@/lib/download"
import { errorText } from "@/lib/errorText"
import { K, profileKey, refetchAfterWrite } from "@/lib/queryKeys"
import {
  AI_HINT_NO_AI,
  deadlineInfo,
  displayTitle,
  ESITO_FILTERS,
  ESITO_LABEL,
  type Esito,
  FOLLOW_HINT,
  FOLLOW_HINT_NO_AI,
  outcomeBadge,
  outcomeDetail,
  requirementText,
  SCADENZA_FILTERS,
  type Scadenza,
  STATE_MARK,
  sourceName,
  sourceText,
} from "./concorsiText"

const SELECT =
  "bg-card border-border-strong text-foreground h-8 rounded-[7px] border px-2 text-sm"

export default function Concorsi({ profileId }: { profileId: string }) {
  const [scadenza, setScadenza] = useState<Scadenza>("aperte")
  const [esito, setEsito] = useState<Esito | "tutti">("tutti")
  const query = useQuery({
    queryKey: profileKey(profileId, "concorsi", scadenza, esito),
    queryFn: () =>
      ConcorsiService.listConcorsi({
        path: { profile_id: profileId },
        query: { scadenza, esito: esito === "tutti" ? undefined : esito },
      }).then((r) => r.data),
  })
  const rows = query.data ?? []
  const today = romeDay(new Date())
  const aiReady = useAiReady("estrattore")
  const evalReady = useAiReady("valutatore")
  return (
    <div className="flex flex-col gap-3" data-testid="concorsi">
      <div className="flex flex-wrap items-center gap-2">
        <select
          aria-label="Scadenza"
          value={scadenza}
          onChange={(e) => setScadenza(e.target.value as Scadenza)}
          className={SELECT}
        >
          {SCADENZA_FILTERS.map((f) => (
            <option key={f.value} value={f.value}>
              {f.label}
            </option>
          ))}
        </select>
        <select
          aria-label="Esito"
          value={esito}
          onChange={(e) => setEsito(e.target.value as Esito | "tutti")}
          className={SELECT}
        >
          {ESITO_FILTERS.map((f) => (
            <option key={f.value} value={f.value}>
              {f.label}
            </option>
          ))}
        </select>
        <span className="text-xs text-muted-foreground">
          Età, cittadinanza e albi si confrontano solo sul PC.
        </span>
      </div>
      <QueryState
        what="i concorsi"
        loading={query.isPending}
        error={query.error}
        onRetry={() => query.refetch()}
        empty={rows.length === 0}
        emptyTitle="Nessun concorso"
        emptyDescription="I bandi arrivano dalle fonti inPA e Gazzetta Ufficiale: accendile nella scheda Fonti, o cambia i filtri."
      >
        <ul className="flex flex-col gap-2">
          {rows.map((row) => (
            <ConcorsoCard
              key={row.job_id}
              profileId={profileId}
              row={row}
              today={today}
              aiReady={aiReady}
              evalReady={evalReady}
            />
          ))}
        </ul>
      </QueryState>
    </div>
  )
}

function ConcorsoCard({
  profileId,
  row,
  today,
  aiReady,
  evalReady,
}: {
  profileId: string
  row: ConcorsoRow
  today: string // giorno di Roma, aaaa-mm-gg
  aiReady: boolean // c'è un'AI per l'Estrattore
  evalReady: boolean // c'è un'AI per il Valutatore: senza, l'annuncio non sarà valutato
}) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const fileRef = useRef<HTMLInputElement>(null)
  const refresh = () =>
    refetchAfterWrite(queryClient, profileKey(profileId, "concorsi"))
  const follow = useMutation({
    mutationFn: (status: "salvato" | "nuovo") =>
      JobsService.setJobStatus({
        path: { job_id: row.job_id },
        body: { status },
      }),
    meta: { errorToast: false }, // l'errore resta sotto questo concorso
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [K.jobs, profileId] })
      return refresh()
    },
  })
  const upload = useMutation({
    mutationFn: (file: File) =>
      ConcorsiService.uploadBando({
        path: { profile_id: profileId, job_id: row.job_id },
        body: { file },
      }),
    meta: { errorToast: false },
    onSuccess: refresh,
  })
  const readAi = useMutation({
    mutationFn: () =>
      ConcorsiService.readRequirementsWithAi({
        path: { profile_id: profileId, job_id: row.job_id },
      }),
    meta: { errorToast: false },
    onSuccess: refresh,
  })
  // «Aggiungi al calendario»: la scadenza con lo stesso UID del feed (T6), così chi è abbonato non la vede doppia
  const addToCalendar = useMutation({
    mutationFn: async () => {
      const res = await CalendarService.deadlineDownload({
        path: { profile_id: profileId, job_id: row.job_id },
        responseType: "blob",
      })
      saveBlob(res.data, "Scadenza_concorso.ics")
    },
    meta: { errorToast: false }, // l'errore resta sotto questo concorso
  })
  const askAi = async () => {
    const cost = await costOf("estrattore")
    const ok = await confirm({
      title: "Leggere i requisiti con l'AI?",
      description: `All'AI va solo il testo del bando, senza dati del tuo profilo; il confronto resta sul PC. Una volta sola per bando. Costo stimato: ${cost ?? "non disponibile"}.`,
      confirmLabel: "Leggi con l'AI",
      destructive: false,
    })
    if (ok) readAi.mutate()
  }
  const busy = follow.isPending || upload.isPending || readAi.isPending
  const error =
    follow.error ?? upload.error ?? readAi.error ?? addToCalendar.error
  const hintId = `concorso-${row.job_id}-segui`
  const aiHintId = `concorso-${row.job_id}-ai`
  const title = displayTitle(row)
  const badge = outcomeBadge(row)
  const deadline = deadlineInfo(row.scadenza, today)
  return (
    <li
      className="flex flex-col gap-2 rounded-lg border bg-card p-3"
      data-testid={`concorso-${row.job_id}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-medium break-words" title={title.tooltip}>
            {title.text}
          </p>
          <p className="text-sm text-muted-foreground break-words">
            {row.ente && <>{row.ente} · </>}
            <span
              className={
                deadline.tone === "destructive"
                  ? "font-medium text-destructive"
                  : deadline.tone === "warning"
                    ? "font-medium text-warning"
                    : undefined
              }
            >
              {deadline.text}
            </span>
            {` · ${sourceName(row.fonte)}`}
          </p>
        </div>
        <Badge tone={badge.tone}>{badge.label}</Badge>
      </div>
      <p className="text-sm">{outcomeDetail(row)}</p>
      {row.requisiti.length > 0 && (
        <ul className="flex flex-wrap gap-1.5 text-xs">
          {row.requisiti.map((r) => (
            <li
              key={`${r.tipo}-${r.valore}`}
              className="rounded-sm bg-surface-2 px-1.5 py-0.5"
              title={sourceText(r)}
            >
              <span aria-hidden>{STATE_MARK[r.stato]} </span>
              {requirementText(r)}
              <span className="sr-only"> ({ESITO_LABEL[r.stato]})</span>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <Button
          size="sm"
          variant={row.seguito ? "secondary" : "default"}
          disabled={busy || !row.valutato}
          aria-describedby={row.valutato ? undefined : hintId}
          onClick={() => follow.mutate(row.seguito ? "nuovo" : "salvato")}
        >
          {row.seguito ? "Non seguire più" : "Segui"}
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={busy}
          onClick={() => fileRef.current?.click()}
        >
          {row.pdf ? "Carica un altro PDF" : "Carica il PDF del bando"}
        </Button>
        <input
          ref={fileRef}
          type="file"
          accept="application/pdf,.pdf"
          className="hidden"
          aria-label="PDF del bando"
          onChange={(e) => {
            const input = e.currentTarget
            const file = input.files?.[0]
            input.value = "" // lo stesso file si può scegliere di nuovo
            if (file) upload.mutate(file)
          }}
        />
        {row.ai_possibile && (
          <Button
            size="sm"
            variant="outline"
            disabled={busy || !aiReady}
            aria-describedby={aiReady ? undefined : aiHintId}
            onClick={askAi}
          >
            Leggi i requisiti con l'AI
          </Button>
        )}
        {row.scadenza && (
          <Button
            size="sm"
            variant="outline"
            disabled={addToCalendar.isPending}
            onClick={() => addToCalendar.mutate()}
          >
            <CalendarPlus aria-hidden="true" />
            Aggiungi al calendario
          </Button>
        )}
        {row.url && (
          <Button size="sm" variant="ghost" asChild>
            <a href={row.url} target="_blank" rel="noopener noreferrer">
              Apri il bando
            </a>
          </Button>
        )}
      </div>
      <DisabledHint
        id={hintId}
        reason={
          row.valutato ? null : evalReady ? FOLLOW_HINT : FOLLOW_HINT_NO_AI
        }
      />
      <DisabledHint
        id={aiHintId}
        reason={row.ai_possibile && !aiReady ? AI_HINT_NO_AI : null}
      />
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {errorText(error)}
        </p>
      )}
    </li>
  )
}
