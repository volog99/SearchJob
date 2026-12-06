// «Salvato alle …» nella barra di stato: apre «Le mie azioni» con Annulla (spec ridisegno R2, F17, C127).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useState } from "react"
import { toast } from "sonner"

import { UseractionsService } from "@/client"
import { SAVED_TOAST_ID } from "@/components/Jobs/saveUndo"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import useActiveProfile from "@/hooks/useActiveProfile"
import { formatTime } from "@/hooks/useSaveStatus"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import { OPEN_MY_ACTIONS } from "@/lib/shortcuts"
import { MyActionsList } from "./MyActionsList"

/** «Salvato alle 10:42 · 2 azioni»; senza salvataggi in questa sessione resta «Le mie azioni». */
export function savedLabel(savedAt: Date | null, count: number): string {
  const actions = count
    ? ` · ${count} ${count === 1 ? "azione" : "azioni"}`
    : ""
  return savedAt
    ? `Salvato alle ${formatTime(savedAt)}${actions}`
    : `Le mie azioni${actions}`
}

export default function MyActionsButton({ savedAt }: { savedAt: Date | null }) {
  const { active } = useActiveProfile()
  const id = active?.id ?? ""
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const [errors, setErrors] = useState<Record<string, string>>({})
  useEffect(() => {
    const show = () => setOpen(true) // dalla palette: «Le mie azioni di oggi»
    window.addEventListener(OPEN_MY_ACTIONS, show)
    return () => window.removeEventListener(OPEN_MY_ACTIONS, show)
  }, [])
  useEffect(() => {
    // l'avviso «Annuncio salvato» ha il suo Annulla: con il pannello aperto resterebbero due Annulla, uno coperto
    if (open) toast.dismiss(SAVED_TOAST_ID)
  }, [open])
  const list = useQuery({
    queryKey: [K.userActions, id],
    queryFn: () =>
      UseractionsService.listUserActions({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
    refetchInterval: open ? 5000 : 60000,
    meta: { errorToast: false },
  })
  const actions = list.data ?? []
  const undo = useMutation({
    mutationFn: (actionId: string) =>
      UseractionsService.undoUserAction({ path: { action_id: actionId } }).then(
        (r) => r.data,
      ),
    meta: { errorToast: false }, // l'errore resta sulla riga dell'azione
    onSuccess: (done) => {
      setErrors((e) => ({ ...e, [done.id]: "" }))
      toast.success(`Annullato: ${done.label}`)
      // l'annullamento può cambiare qualunque pagina aperta: si rilegge tutto ciò che è a schermo
      queryClient.invalidateQueries()
    },
    onError: (err, actionId) => {
      setErrors((e) => ({
        ...e,
        [actionId]: errorText(err, "Non riesco ad annullare questa azione."),
      }))
      queryClient.invalidateQueries({ queryKey: [K.userActions, id] })
    },
  })
  const pending = actions.filter((a) => !a.undone).length
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          aria-haspopup="dialog"
          title="Le mie azioni di oggi, con Annulla"
          className="hover:bg-surface-3 hover:text-foreground -ml-1.5 flex items-center gap-2 rounded px-1.5 outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {savedLabel(savedAt, pending)}
        </button>
      </PopoverTrigger>
      <PopoverContent
        side="top"
        align="start"
        className="w-[460px] max-w-[calc(100vw-1rem)] p-0"
        aria-label="Le mie azioni di oggi"
      >
        <MyActionsList
          actions={actions}
          errors={errors}
          onClose={() => setOpen(false)}
          pendingId={undo.isPending ? (undo.variables ?? null) : null}
          onUndo={(actionId) => {
            setErrors((e) => ({ ...e, [actionId]: "" }))
            undo.mutate(actionId)
          }}
        />
      </PopoverContent>
    </Popover>
  )
}
