// Ricerche salvate degli Annunci (spec otto funzioni §2.3, ridisegno F12): elenco con i nuovi, periodicità e avviso,
// crea, aggiorna, duplica, elimina (con Annulla: si ricrea com'era).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { SavedSearchesService } from "@/client"
import { activeFilters, type JobFilters } from "@/lib/jobFilters"
import { K } from "@/lib/queryKeys"

export type Frequency = "manuale" | "automatica" | "giornaliera" | "settimanale"

export default function useSavedSearches(profileId: string, enabled = true) {
  const queryClient = useQueryClient()
  const key = [K.savedSearches, profileId]
  const list = useQuery({
    queryKey: key,
    queryFn: () =>
      SavedSearchesService.searchesListSaved({
        path: { profile_id: profileId },
      }).then((r) => r.data),
    enabled: Boolean(profileId) && enabled,
  })
  const refresh = () => queryClient.invalidateQueries({ queryKey: key })
  const path = (id: string) => ({ profile_id: profileId, search_id: id })
  const create = useMutation({
    mutationFn: (v: {
      name: string
      filters: JobFilters
      frequency?: Frequency
      alert?: boolean
    }) =>
      SavedSearchesService.searchesCreateSaved({
        path: { profile_id: profileId },
        body: {
          name: v.name,
          filters: activeFilters(v.filters),
          frequency: v.frequency ?? "manuale",
          alert: v.alert ?? false,
        },
      }).then((r) => r.data),
    onSettled: refresh,
  })
  const update = useMutation({
    mutationFn: (v: {
      id: string
      name?: string
      filters?: JobFilters
      seen?: boolean
      frequency?: Frequency
      alert?: boolean
    }) =>
      SavedSearchesService.searchesUpdateSaved({
        path: path(v.id),
        body: {
          name: v.name ?? null,
          filters: v.filters ? activeFilters(v.filters) : null,
          seen: v.seen ?? false,
          frequency: v.frequency ?? null,
          alert: v.alert ?? null,
        },
      }).then((r) => r.data),
    onSettled: refresh,
  })
  const duplicate = useMutation({
    mutationFn: (id: string) =>
      SavedSearchesService.searchesDuplicateSaved({ path: path(id) }).then(
        (r) => r.data,
      ),
    onSettled: refresh,
  })
  const remove = useMutation({
    mutationFn: (id: string) =>
      SavedSearchesService.searchesDeleteSaved({ path: path(id) }),
    onSettled: refresh,
  })
  return { list, create, update, duplicate, remove }
}
