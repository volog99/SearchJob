// Avviso immediato di un'azione non riuscita (clic dell'utente o lavoro in background) con «Indaga» e «Ignora».
import { useQuery } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { type ActionLog, ActionsService } from "@/client"
import { useBusyPoll } from "@/components/Tasks/useActiveTasks"
import { ACTION_FAILED } from "@/lib/actionLog"
import { errorShownRecently, markErrorShown, recentNotice } from "@/lib/notices"
import { K } from "@/lib/queryKeys"
import InvestigateDialog from "./InvestigateDialog"

// Un solo avviso alla volta: il nuovo sostituisce il vecchio e si chiude da solo (resta nella campanella).
const TOAST_ID = "azione-fallita"
const TOAST_MS = 15_000

export default function ActionWatcher() {
  const since = useRef(new Date().toISOString())
  const shown = useRef(new Set<string>())
  const [open, setOpen] = useState<ActionLog | null>(null)
  const show = (row: ActionLog, fromClick = false) => {
    if (!row.id || shown.current.has(row.id)) return
    shown.current.add(row.id)
    // la pagina ha già mostrato il suo errore per questo clic: niente secondo avviso, si completa il suo
    const page = fromClick ? recentNotice() : null
    if (fromClick && !page && errorShownRecently()) return
    markErrorShown()
    toast.error(`Non riuscito: ${row.action}`, {
      id: page?.id ?? TOAST_ID,
      description:
        page?.description ??
        row.message ??
        "L'azione non ha dato il risultato atteso.",
      duration: TOAST_MS,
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
    const handler = (e: Event) =>
      show((e as CustomEvent<ActionLog>).detail, true)
    window.addEventListener(ACTION_FAILED, handler)
    return () => window.removeEventListener(ACTION_FAILED, handler)
  })
  // anche gli esiti mancati dei lavori in background, mentre l'app è aperta
  const poll = useBusyPoll(10000) // solo mentre lavora qualcosa (P4)
  const failures = useQuery({
    queryKey: [K.actionFailures],
    queryFn: () =>
      ActionsService.listFailures({ query: { after: since.current } }).then(
        (r) => r.data,
      ),
    refetchInterval: poll,
    meta: { errorToast: false },
  })
  useEffect(() => {
    for (const row of failures.data ?? []) show(row)
  })
  return open ? (
    <InvestigateDialog row={open} onClose={() => setOpen(null)} />
  ) : null
}
