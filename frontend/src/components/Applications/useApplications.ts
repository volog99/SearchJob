// Elenco delle candidature del profilo: una sola query per le tre pagine (Candidature, Risultati, Offerte).
import { useQuery } from "@tanstack/react-query"

import { ApplicationsService } from "@/client"
import { K } from "@/lib/queryKeys"

export default function useApplications(profileId: string) {
  return useQuery({
    queryKey: [K.applications, profileId],
    queryFn: () =>
      ApplicationsService.listApplications({
        path: { profile_id: profileId },
      }).then((r) => r.data),
    enabled: Boolean(profileId),
  })
}
