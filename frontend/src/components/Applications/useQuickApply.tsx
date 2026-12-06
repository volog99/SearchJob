// «Candidati» da qualunque pagina (R8b, scelta A del capo, 06/12/2026): il clic crea SOLO la bozza e resta dov'è.
// Un avviso dice che la bozza c'è e porta alla candidatura; l'invio parte soltanto da «Conferma», che sta
// nell'anteprima della candidatura (mai da questo clic).

import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"
import { useRef } from "react"
import { toast } from "sonner"

import { type ApplicationOut, ApplicationsService } from "@/client"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"

/** Cosa dice l'avviso dopo il clic: la bozza è pronta da rivedere, oppure c'è un motivo che la ferma. */
export function draftMessage(app: ApplicationOut): string {
  const name = app.title ?? "l'annuncio"
  if (app.status === "serve_intervento")
    return app.reason
      ? `Bozza per «${name}» ferma: ${app.reason}`
      : `Bozza per «${name}» ferma: serve il tuo intervento`
  if (app.sent_at) return `Per «${name}» c'è già una candidatura inviata`
  return `Bozza pronta per «${name}». Non è partito nulla: la controlli e confermi tu.`
}

export function useQuickApply(profileId: string) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const { showErrorToast } = useCustomToast()
  const busy = useRef(false) // doppio clic: «disabled» arriva solo al render successivo
  const apply = useMutation({
    mutationFn: (jobId: string) =>
      ApplicationsService.apply({
        path: { profile_id: profileId, job_id: jobId },
      }).then((r) => r.data),
    meta: { errorToast: false }, // l'errore si dice qui, una volta sola
    onSuccess: (app) => {
      if (!app) return
      toast(draftMessage(app), {
        action: {
          label: "Apri la candidatura",
          onClick: () =>
            navigate({ to: "/candidature", search: { app: app.id } }),
        },
      })
    },
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: () => {
      busy.current = false
      queryClient.invalidateQueries({ queryKey: [K.applications, profileId] })
      queryClient.invalidateQueries({ queryKey: [K.dashboard, profileId] })
    },
  })
  const start = (jobId: string) => {
    if (busy.current) return
    busy.current = true
    apply.mutate(jobId)
  }
  return { start, pending: apply.isPending }
}
