// Chiavi di cache condivise (F1, F11): un solo posto, così chi scrive e chi legge usano la stessa chiave.
import type { QueryClient } from "@tanstack/react-query"

type Id = string | null | undefined

/** Elenco dei profili: lo legge anche la «Scheda personale». */
export const PROFILES_KEY = ["profiles"] as const

/** Dati di un profilo: `profileKey(id, "answers")`, `profileKey(id, "preferences")`… */
export const profileKey = (id: Id, ...parts: unknown[]) =>
  ["profile", id, ...parts] as const

/** Dopo ogni modifica al profilo: rilegge l'elenco (scheda) e tutti i dati del profilo. */
export function refreshProfile(queryClient: QueryClient, id: Id) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: PROFILES_KEY }),
    queryClient.invalidateQueries({ queryKey: profileKey(id) }),
  ])
}
