// «Salva» con Annulla (F17, F18): l'azione è nel registro di «Le mie azioni»; l'Annulla dell'avviso annulla proprio
// quella riga, così il registro e l'annuncio dicono la stessa cosa.
import type { QueryClient } from "@tanstack/react-query"

import { UseractionsService } from "@/client"
import { K } from "@/lib/queryKeys"

export const savedLabel = (title?: string | null) =>
  title ? `Annuncio salvato: ${title}` : "Annuncio salvato"

/** Annulla la riga «Annuncio salvato» ancora aperta di quell'annuncio; false se non c'è più niente da annullare. */
export async function undoSavedJob(
  profileId: string,
  title: string | undefined,
  queryClient: QueryClient,
): Promise<boolean> {
  try {
    const list = await UseractionsService.listUserActions({
      path: { profile_id: profileId },
    }).then((r) => r.data)
    const row = list.find(
      (a) =>
        a.kind === "annuncio_salvato" &&
        !a.undone &&
        a.label === savedLabel(title),
    )
    if (!row) return false
    await UseractionsService.undoUserAction({ path: { action_id: row.id } })
    return true
  } finally {
    // lo stato dell'annuncio, il registro e la barra di stato si rileggono comunque
    queryClient.invalidateQueries({ queryKey: [K.jobs, profileId] })
    queryClient.invalidateQueries({ queryKey: [K.userActions, profileId] })
  }
}
