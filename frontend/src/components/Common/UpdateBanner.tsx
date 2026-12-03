// Avviso sotto l'intestazione (spec otto funzioni §2.7): c'è una versione nuova di SearchJob, oppure l'ultimo
// aggiornamento non è riuscito e avvia.ps1 è tornato alla versione di prima. «Aggiorna» sta in Impostazioni → Sistema.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Sparkles, TriangleAlert } from "lucide-react"

import { type UpdateStatus, UpdatesService } from "@/client"
import { Button } from "@/components/ui/button"
import { formatDateTime } from "@/lib/dates"
import { K } from "@/lib/queryKeys"

const REFRESH_MS = 30 * 60 * 1000 // il backend controlla ogni 6 ore: basta rileggere lo stato ogni tanto

const ROW = "flex min-h-9 items-center gap-3 border-b px-4 py-1 text-[13px]"

export function UpdateBannerView({
  status,
  onDismiss,
}: {
  status: UpdateStatus | undefined
  onDismiss: () => void
}) {
  if (status?.failed_at)
    return (
      <div
        role="status"
        data-slot="update-banner"
        className={`bg-warning-soft text-warning ${ROW}`}
      >
        <TriangleAlert className="size-4 shrink-0" aria-hidden="true" />
        <span className="min-w-0 flex-1">
          Aggiornamento non riuscito
          {status.failed_at !== "?"
            ? ` (${formatDateTime(status.failed_at)})`
            : ""}
          : SearchJob è tornato alla versione di prima, con i dati di prima.
          Dettagli in <span className="font-mono">data\logs\avvio.log</span>.
        </span>
        <Button size="sm" variant="ghost" onClick={onDismiss}>
          Chiudi
        </Button>
      </div>
    )
  if (!status?.available || status.updating) return null
  return (
    <div
      role="status"
      data-slot="update-banner"
      className={`bg-info-soft text-info ${ROW}`}
    >
      <Sparkles className="size-4 shrink-0" aria-hidden="true" />
      <span className="min-w-0 flex-1">
        C'è una versione nuova di SearchJob.
      </span>
      <Link
        to="/settings/$section"
        params={{ section: "sistema" }}
        className="font-medium underline underline-offset-4"
      >
        Vedi le novità e aggiorna
      </Link>
    </div>
  )
}

export default function UpdateBanner() {
  const qc = useQueryClient()
  const { data } = useQuery({
    queryKey: [K.updates],
    queryFn: () => UpdatesService.readUpdateStatus().then((r) => r.data),
    refetchInterval: REFRESH_MS,
    refetchOnWindowFocus: false,
    meta: { errorToast: false },
  })
  const dismiss = useMutation({
    mutationFn: () => UpdatesService.dismissUpdateFailure().then((r) => r.data),
    onSuccess: (next) => qc.setQueryData([K.updates], next),
  })
  return <UpdateBannerView status={data} onDismiss={() => dismiss.mutate()} />
}
