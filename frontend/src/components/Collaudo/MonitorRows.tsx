// Righe del Monitor copiate dal server alla fine della prova, con le stesse righe e frasi della finestra del Monitor
// (componente `Monitor/EventList`), in sola lettura. «Parziali» se il buffer non arrivava così indietro.
import { useQuery } from "@tanstack/react-query"
import { Activity } from "lucide-react"
import { useMemo } from "react"

import { AiService, CollaudoService } from "@/client"
import EventList from "@/components/Monitor/EventList"
import { EMPTY, reduce } from "@/components/Monitor/model"
import { K } from "@/lib/queryKeys"
import { COLUMN_LABEL, type Column } from "./model"

export default function MonitorRows({
  giro,
  voce,
  prova,
  colonna,
}: {
  giro: number
  voce: string
  prova: number
  colonna: Column
}) {
  const rows = useQuery({
    queryKey: [K.collaudo, "monitor", giro, voce, prova],
    queryFn: async () =>
      (
        await CollaudoService.collaudoMonitorRows({
          path: { giro, voce, prova },
        })
      ).data,
    meta: { errorToast: false },
  })
  const roles = useQuery({
    queryKey: [K.monitorRoles],
    queryFn: async () => {
      try {
        const { data } = await AiService.listRoleSettings()
        return Object.fromEntries(data.map((r) => [r.role, r.label]))
      } catch {
        return {}
      }
    },
  })
  const groups = useMemo(
    () => (rows.data?.righe ?? []).reduce(reduce, EMPTY).groups,
    [rows.data],
  )
  const n = rows.data?.righe.length ?? 0
  return (
    <section className="mon" data-testid="collaudo-monitor">
      <div className="monh">
        <span>
          <Activity aria-hidden className="ic" /> Monitor · prova {prova} di{" "}
          {COLUMN_LABEL[colonna]} · <span className="mono">{n}</span> righe
        </span>
        {rows.data?.parziale && <span>righe parziali</span>}
      </div>
      {rows.isError ? (
        <p className="hint" style={{ padding: "0 12px 12px" }}>
          Le righe del Monitor di questa prova non ci sono.
        </p>
      ) : n === 0 && !rows.isPending ? (
        <p className="hint" style={{ padding: "0 12px 12px" }}>
          Nessuna riga del Monitor per questa prova.
        </p>
      ) : (
        <div className="monbody">
          <EventList
            groups={groups}
            filter="tutto"
            now={Date.now()}
            roles={roles.data ?? {}}
          />
        </div>
      )}
    </section>
  )
}
