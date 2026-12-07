// Dati ESCO scaricati dall'app (tappa T3b): «Scarica» al clic, avanzamento mentre scarica, errore chiaro con
// «Riprova» (riprende da dove si era fermato). Con i dati pronti non mostra nulla.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef } from "react"

import { AffinityService, type EscoStatus } from "@/client"
import { Button } from "@/components/ui/button"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import { TASK_STARTED } from "@/lib/waitTask"

export const ESCO_NOTE =
  "Circa 85 MB dalla Commissione europea, una volta sola (circa 15 minuti): dal PC non esce nessun tuo dato."
export const STATUS_UNKNOWN = "Non riesco a leggere lo stato dei dati ESCO."

/** Frase per lo stato dei dati ESCO; vuota quando sono pronti. */
export function escoLine(status: EscoStatus): string {
  if (status.state === "missing")
    return status.message || "Dati ESCO non ancora scaricati."
  if (status.state === "downloading")
    return `Dati ESCO in scaricamento (${status.progress ?? 0}%).`
  if (status.state === "error") return status.message ?? ""
  return ""
}

export default function EscoDownload({ onReady }: { onReady?: () => void }) {
  const queryClient = useQueryClient()
  const status = useQuery({
    queryKey: [K.escoStatus],
    queryFn: () => AffinityService.escoStatus().then((r) => r.data),
    refetchInterval: (q) =>
      q.state.data?.state === "downloading" ? 3000 : false,
    meta: { errorToast: false },
  })
  const download = useMutation({
    mutationFn: () => AffinityService.escoDownload().then((r) => r.data),
    onSuccess: (data) => {
      window.dispatchEvent(new CustomEvent(TASK_STARTED))
      queryClient.setQueryData([K.escoStatus], data)
    },
    meta: { errorToast: false },
  })
  const state = status.data?.state
  const before = useRef(state)
  // a scaricamento finito chi mostra i dati li rilegge una volta
  useEffect(() => {
    if (state === "ready" && before.current && before.current !== "ready")
      onReady?.()
    before.current = state
  }, [state, onReady])
  if (status.isError && !status.data)
    return (
      <div className="flex flex-col gap-2 p-4 text-sm" data-testid="dati-esco">
        <p role="alert">{STATUS_UNKNOWN}</p>
        <Button
          size="sm"
          variant="outline"
          className="self-start"
          disabled={status.isFetching}
          onClick={() => status.refetch()}
        >
          Riprova
        </Button>
      </div>
    )
  if (!status.data || state === "ready") return null
  const failure = download.error
  return (
    <div className="flex flex-col gap-2 p-4 text-sm" data-testid="dati-esco">
      {/* solo il testo di stato si legge ad alta voce quando cambia, non pulsanti e note */}
      <div aria-live="polite">
        <p className={state === "error" ? "text-destructive" : undefined}>
          {escoLine(status.data)}
        </p>
        {state === "downloading" && status.data.detail && (
          <p className="text-muted-foreground text-xs">{status.data.detail}</p>
        )}
      </div>
      {state === "downloading" ? (
        <div
          className="h-2 rounded-full bg-muted"
          role="progressbar"
          aria-label="Scaricamento dei dati ESCO"
          aria-valuenow={status.data.progress ?? 0}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <div
            className="h-2 rounded-full bg-primary"
            style={{ width: `${Math.max(2, status.data.progress ?? 0)}%` }}
          />
        </div>
      ) : (
        <>
          <Button
            size="sm"
            variant="outline"
            className="self-start"
            disabled={download.isPending}
            onClick={() => download.mutate()}
          >
            {state === "error" ? "Riprova" : "Scarica"}
          </Button>
          <p className="text-muted-foreground text-xs">{ESCO_NOTE}</p>
        </>
      )}
      {failure && (
        <p role="alert" className="text-destructive">
          {errorText(failure)}
        </p>
      )}
    </div>
  )
}
