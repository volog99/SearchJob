// «Candidatura veloce» da qualunque pagina (collaudo C0d, precisazione del capo del 05/12/2026): il clic apre subito la
// finestra dell'anteprima nella stessa pagina, che mostra l'attesa mentre CV e lettera si preparano. Il clic prepara
// soltanto: l'invio parte da «Conferma» nella finestra.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useRef, useState } from "react"

import { ApplicationsService } from "@/client"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import SendPreviewDialog from "./SendPreviewDialog"

export function useQuickApply(profileId: string) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const [open, setOpen] = useState(false)
  const openRef = useRef(false) // l'esito arriva dopo: la finestra può essere già chiusa
  const busy = useRef(false) // doppio clic: «disabled» arriva solo al render successivo
  const apply = useMutation({
    mutationFn: (jobId: string) =>
      ApplicationsService.apply({
        path: { profile_id: profileId, job_id: jobId },
      }).then((r) => r.data),
    meta: { errorToast: false }, // l'errore si vede nella finestra
    onError: (e) => {
      if (!openRef.current) showErrorToast(errorText(e))
    },
    onSettled: () => {
      busy.current = false
      queryClient.invalidateQueries({ queryKey: [K.applications, profileId] })
      queryClient.invalidateQueries({ queryKey: [K.dashboard, profileId] })
    },
  })
  const close = () => {
    openRef.current = false
    setOpen(false)
  }
  const start = (jobId: string) => {
    if (busy.current) return
    busy.current = true
    openRef.current = true
    apply.reset()
    setOpen(true)
    apply.mutate(jobId)
  }
  const dialog = open ? (
    <SendPreviewDialog
      app={apply.data ?? null}
      preparing={apply.isPending}
      prepareError={apply.isError ? apply.error : null}
      profileId={profileId}
      onClose={close}
    />
  ) : null
  return { start, dialog, pending: apply.isPending }
}
