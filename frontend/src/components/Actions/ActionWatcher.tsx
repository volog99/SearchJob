// Avviso immediato di un'azione non riuscita (clic dell'utente o lavoro in background) con «Indaga» e «Ignora».
import { useQuery } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { type ActionLog, ActionsService } from "@/client"
import { ACTION_FAILED } from "@/lib/actionLog"
import InvestigateDialog from "./InvestigateDialog"

export default function ActionWatcher() {
  const since = useRef(new Date().toISOString())
  const shown = useRef(new Set<string>())
  const [open, setOpen] = useState<ActionLog | null>(null)
  const show = (row: ActionLog) => {
    if (!row.id || shown.current.has(row.id)) return
    shown.current.add(row.id)
    toast.error(`Non riuscito: ${row.action}`, {
      id: `azione-${row.id}`,
      description: row.message ?? "L'azione non ha dato il risultato atteso.",
      duration: Number.POSITIVE_INFINITY,
      action: { label: "Indaga", onClick: () => setOpen(row) },
      cancel: {
        label: "Ignora",
        onClick: () => {
          ActionsService.markSeen({ path: { log_id: row.id ?? "" } }).catch(
            () => {},
          )
        },
      },
    })
  }
  useEffect(() => {
    const handler = (e: Event) => show((e as CustomEvent<ActionLog>).detail)
    window.addEventListener(ACTION_FAILED, handler)
    return () => window.removeEventListener(ACTION_FAILED, handler)
  })
  // anche gli esiti mancati dei lavori in background, mentre l'app è aperta
  const failures = useQuery({
    queryKey: ["action-failures"],
    queryFn: () =>
      ActionsService.listFailures({ query: { after: since.current } }).then(
        (r) => r.data,
      ),
    refetchInterval: 10_000,
    meta: { errorToast: false },
  })
  useEffect(() => {
    for (const row of failures.data ?? []) show(row)
  })
  return open ? (
    <InvestigateDialog row={open} onClose={() => setOpen(null)} />
  ) : null
}
