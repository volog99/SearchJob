// Stato in alto: server (secondo il flusso), Ollama, browser e lavori. Chiesto ogni 5 s solo a finestra visibile
// (`refetchIntervalInBackground` resta spento).
import { useQuery } from "@tanstack/react-query"
import { AxiosError } from "axios"
import { useEffect } from "react"

import { MonitorService } from "@/client"
import { autoLogin } from "@/hooks/useAuth"
import { K } from "@/lib/queryKeys"
import { cn } from "@/lib/utils"

const OLLAMA = {
  attivo: "attivo",
  spento: "spento",
  non_collegato: "non collegato",
}

function Item({
  name,
  value,
  on,
}: {
  name: string
  value: string
  on: boolean
}) {
  return (
    <li className="flex items-center gap-1">
      <span
        aria-hidden
        className={cn(
          "size-2 rounded-full",
          on ? "bg-success" : "border border-muted-foreground",
        )}
      />
      {name}: {value}
    </li>
  )
}

export default function StatusHeader({
  connected,
  onDenied,
}: {
  connected: boolean | null
  onDenied: () => void
}) {
  const status = useQuery({
    queryKey: [K.monitorStatus],
    // il 401 si gestisce qui: il gestore globale porterebbe la finestra alla pagina di accesso
    queryFn: async () => {
      try {
        return (await MonitorService.monitorStatus()).data
      } catch (error) {
        const code = error instanceof AxiosError ? error.response?.status : 0
        // utente unico: prima un token nuovo senza password, si rilegge al giro dopo
        if (code === 403 || (code === 401 && !(await autoLogin())))
          return "negato" as const
        throw error
      }
    },
    refetchInterval: 5000,
    staleTime: 0,
    gcTime: 0, // dopo un nuovo accesso non si riparte dal «negato» ricordato
    retry: false,
    meta: { errorToast: false },
  })
  const denied = status.data === "negato"
  useEffect(() => {
    if (denied) onDenied()
  }, [denied, onDenied])
  const data = status.data === "negato" ? undefined : status.data
  return (
    <ul
      aria-label="Stato"
      data-testid="monitor-stato"
      className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-foreground-secondary"
    >
      <Item
        name="Server"
        value={
          connected === null
            ? "in collegamento"
            : connected
              ? "collegato"
              : "non collegato"
        }
        on={connected === true}
      />
      {data && (
        <>
          <Item
            name="Ollama"
            value={OLLAMA[data.ollama]}
            on={data.ollama === "attivo"}
          />
          <Item
            name="Browser"
            value={data.browser_in_use ? "in uso" : "fermo"}
            on={data.browser_in_use}
          />
          <Item
            name="Lavori"
            value={`${data.running} in corso, ${data.queued} in coda`}
            on={data.running > 0}
          />
        </>
      )}
    </ul>
  )
}
