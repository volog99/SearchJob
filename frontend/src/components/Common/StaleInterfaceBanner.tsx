// Avviso «interfaccia non aggiornata» (stabilizzazione S2, errore 290): all'avvio la build è fallita e resta la
// versione precedente. Il segnale cambia solo a un nuovo avvio, quindi basta una lettura per caricamento.
import { useQuery } from "@tanstack/react-query"
import { TriangleAlert } from "lucide-react"

import { UtilsService } from "@/client"
import { formatDateTime } from "@/lib/dates"
import { K } from "@/lib/queryKeys"

export default function StaleInterfaceBanner() {
  const { data } = useQuery({
    queryKey: [K.startupStatus],
    queryFn: () => UtilsService.startupStatus().then((r) => r.data),
    staleTime: Infinity,
    refetchOnWindowFocus: false,
  })
  if (!data?.interface_stale) return null
  return (
    <div
      role="status"
      data-slot="stale-interface-banner"
      className="bg-warning-soft text-warning flex min-h-9 items-center gap-3 border-b px-4 py-1 text-[13px]"
    >
      <TriangleAlert className="size-4 shrink-0" aria-hidden="true" />
      <span className="min-w-0 flex-1">
        Interfaccia non aggiornata
        {data.since
          ? ` (compilazione fallita il ${formatDateTime(data.since)})`
          : ""}
        : stai usando la versione precedente. Dettagli in{" "}
        <span className="font-mono">data\logs\avvio.log</span>; al prossimo
        avvio si riprova.
      </span>
    </div>
  )
}
