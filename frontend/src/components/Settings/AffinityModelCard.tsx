// Modello dell'affinità in locale (spec 2026-11-11 §5.2): si scarica una volta, su richiesta; senza, tutto spento.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { AffinityService } from "@/client"
import { useBusyPoll } from "@/components/Tasks/useActiveTasks"
import { Button } from "@/components/ui/button"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import { TASK_STARTED } from "@/lib/waitTask"

export default function AffinityModelCard() {
  const queryClient = useQueryClient()
  const poll = useBusyPoll(3000) // mentre scarica, lo stato si aggiorna da solo
  const status = useQuery({
    queryKey: [K.affinityStatus],
    queryFn: () => AffinityService.affinityStatus().then((r) => r.data),
    refetchInterval: poll,
  })
  const download = useMutation({
    mutationFn: () => AffinityService.affinityDownload(),
    onSuccess: () => {
      window.dispatchEvent(new CustomEvent(TASK_STARTED))
      queryClient.invalidateQueries({ queryKey: [K.affinityStatus] })
    },
  })
  const ready = status.data?.available
  return (
    <div className="flex flex-col gap-2 text-sm" data-testid="modello-affinita">
      <span className="font-medium">Modello locale</span>
      <span className="text-muted-foreground">
        {status.isPending
          ? "Controllo…"
          : ready
            ? `Pronto sul tuo computer (${status.data?.size_mb} MB). Annunci simili, doppioni e prefiltro lo usano.`
            : "Non ancora scaricato: annunci simili e prefiltro restano spenti. Si scarica una volta sola (circa 500 MB); dal PC non esce nessun testo."}
      </span>
      {!ready && !status.isPending && (
        <Button
          variant="outline"
          className="self-start"
          disabled={download.isPending}
          onClick={() => download.mutate()}
        >
          Scarica il modello
        </Button>
      )}
      {download.isError && (
        <p role="alert" className="text-destructive">
          {errorText(download.error)}
        </p>
      )}
    </div>
  )
}
