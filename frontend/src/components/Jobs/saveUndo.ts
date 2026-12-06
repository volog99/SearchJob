// «Salva» con Annulla (F17, F18): l'azione è nel registro di «Le mie azioni»; l'Annulla dell'avviso annulla il
// salvataggio di quell'annuncio per `job_id` (due annunci con lo stesso titolo non si confondono, e vale anche
// dopo mezzanotte, quando la riga non è più nell'elenco di oggi).
import type { QueryClient } from "@tanstack/react-query"

import { UseractionsService } from "@/client"
import { K } from "@/lib/queryKeys"

/** Identificatore dell'avviso «Annuncio salvato»: «Le mie azioni» lo chiude quando si apre (un solo Annulla). */
export const SAVED_TOAST_ID = "annuncio-salvato"

/** Annulla il salvataggio ancora aperto di quell'annuncio; false se non c'è più niente da annullare. */
export async function undoSavedJob(
  profileId: string,
  jobId: string,
  queryClient: QueryClient,
): Promise<boolean> {
  try {
    const res = await UseractionsService.undoSavedJob({
      path: { profile_id: profileId, job_id: jobId },
      throwOnError: false,
    })
    // 409: già annullato o l'annuncio è cambiato dopo; ogni altro errore lo mostra chi chiama
    if (res.error) {
      if (res.response?.status === 409) return false
      throw res.error
    }
    return true
  } finally {
    // lo stato dell'annuncio, il registro e la barra di stato si rileggono comunque
    queryClient.invalidateQueries({ queryKey: [K.jobs, profileId] })
    queryClient.invalidateQueries({ queryKey: [K.userActions, profileId] })
  }
}
