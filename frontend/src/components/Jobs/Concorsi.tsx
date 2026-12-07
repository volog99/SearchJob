// Scheda «Concorsi» della pagina Annunci (spec funzioni prima del collaudo §2.8, T9): i bandi di inPA e della Gazzetta
// Ufficiale con i requisiti confrontati sul PC. «Segui» salva l'annuncio: la scadenza entra negli avvisi e nel
// calendario. Ogni errore resta sulla sua riga.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useRef, useState } from "react"

import { ConcorsiService, type ConcorsoRow, JobsService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import DisabledHint from "@/components/Common/DisabledHint"
import QueryState from "@/components/Common/QueryState"
import { Badge, type BadgeTone } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { formatDate } from "@/lib/dates"
import { errorText } from "@/lib/errorText"
import { K, profileKey, refetchAfterWrite } from "@/lib/queryKeys"
import {
  ESITO_FILTERS,
  ESITO_LABEL,
  type Esito,
  outcomeDetail,
  requirementText,
  SCADENZA_FILTERS,
  type Scadenza,
  STATE_MARK,
  sourceText,
} from "./concorsiText"

const TONE: Record<Esito, BadgeTone> = {
  ok: "success",
  missing: "destructive",
  unknown: "neutral",
}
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
            <ConcorsoCard key={row.job_id} profileId={profileId} row={row} />
          ))}
        </ul>
      </QueryState>
    </div>
  )
}

function ConcorsoCard({
  profileId,
  row,
}: {
  profileId: string
  row: ConcorsoRow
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
  const askAi = async () => {
    const ok = await confirm({
      title: "Leggere i requisiti con l'AI?",
      description:
        "All'AI va solo il testo del bando, senza dati del tuo profilo; il confronto resta sul PC. Costa pochi token, una volta sola per bando.",
      confirmLabel: "Leggi con l'AI",
      destructive: false,
    })
    if (ok) readAi.mutate()
  }
  const busy = follow.isPending || upload.isPending || readAi.isPending
  const error = follow.error ?? upload.error ?? readAi.error
  const hintId = `concorso-${row.job_id}-segui`
  return (
    <li
      className="flex flex-col gap-2 rounded-lg border bg-card p-3"
      data-testid={`concorso-${row.job_id}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-medium break-words">{row.titolo ?? "Bando"}</p>
          <p className="text-sm text-muted-foreground break-words">
            {[
              row.ente,
              row.scadenza
                ? `scade il ${formatDate(row.scadenza)}`
                : "scadenza non indicata",
              row.fonte === "inpa" ? "inPA" : "Gazzetta Ufficiale",
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
        <Badge tone={TONE[row.esito]}>{ESITO_LABEL[row.esito]}</Badge>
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
          <Button size="sm" variant="outline" disabled={busy} onClick={askAi}>
            Leggi i requisiti con l'AI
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
          row.valutato
            ? null
            : "Si può seguire dopo la valutazione dell'annuncio, alla prossima ricerca."
        }
      />
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {errorText(error)}
        </p>
      )}
    </li>
  )
}
