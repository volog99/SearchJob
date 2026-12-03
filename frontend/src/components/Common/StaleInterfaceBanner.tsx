// Avviso «interfaccia non aggiornata» (stabilizzazione S2, errore 290): all'avvio la build è fallita e resta la
// versione precedente. Stessa barra per «riavvia per completare il ripristino» (errori 451 e 455: un
// testo solo, perché l'API non distingue schema vecchio e database rimasto in attesa). I segnali cambiano solo
// a un nuovo avvio, quindi basta una lettura per caricamento.
import { useQuery } from "@tanstack/react-query"
import { TriangleAlert } from "lucide-react"
import type { ReactNode } from "react"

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
  if (!data?.interface_stale && !data?.restore_incomplete) return null
  return (
    <>
      {data.restore_incomplete && (
        <Bar slot="restore-incomplete-banner">
          Riavvia SearchJob per completare il ripristino del database.
        </Bar>
      )}
      {data.interface_stale && (
        <Bar slot="stale-interface-banner">
          Interfaccia non aggiornata
          {data.since
            ? ` (compilazione fallita il ${formatDateTime(data.since)})`
            : ""}
          : stai usando la versione precedente. Dettagli in{" "}
          <span className="font-mono">data\logs\avvio.log</span>; al prossimo
          avvio si riprova.
        </Bar>
      )}
    </>
  )
}

function Bar({ slot, children }: { slot: string; children: ReactNode }) {
  return (
    <div
      role="status"
      data-slot={slot}
      className="bg-warning-soft text-warning flex min-h-9 items-center gap-3 border-b px-4 py-1 text-[13px]"
    >
      <TriangleAlert className="size-4 shrink-0" aria-hidden="true" />
      <span className="min-w-0 flex-1">{children}</span>
    </div>
  )
}
