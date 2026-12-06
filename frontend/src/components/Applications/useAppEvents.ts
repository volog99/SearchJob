// Registro di una candidatura: una sola query per il pannello (cronologia, avviso del sollecito fermato).
import { useQuery } from "@tanstack/react-query"

import { ApplicationsService } from "@/client"
import { K } from "@/lib/queryKeys"

export default function useAppEvents(appId: string) {
  return useQuery({
    queryKey: [K.events, appId],
    queryFn: () =>
      ApplicationsService.listEvents({ path: { application_id: appId } }).then(
        (r) => r.data,
      ),
  })
}
