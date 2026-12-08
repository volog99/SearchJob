// Missioni e stato git del giro in vista. `refresh` rilegge `/missioni` una richiesta alla volta: un evento arrivato
// durante la lettura ne fa partire un'altra alla fine, così l'ultimo cambio non si perde.
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { useCallback, useRef } from "react"

import { CollaudoService } from "@/client"
import { K } from "@/lib/queryKeys"

const quiet = { errorToast: false } as const

export function useMissions(giro: number | null) {
  const queryClient = useQueryClient()
  const missions = useQuery({
    queryKey: [K.collaudo, "missioni", giro],
    queryFn: async () =>
      (await CollaudoService.collaudoMissions({ query: { giro } })).data,
    enabled: giro !== null,
    meta: quiet,
  })
  const git = useQuery({
    queryKey: [K.collaudo, "git"],
    queryFn: async () => (await CollaudoService.collaudoGit()).data,
    meta: quiet,
  })
  const running = useRef(false)
  const again = useRef(false)
  const refresh = useCallback(async () => {
    if (running.current) {
      again.current = true
      return
    }
    running.current = true
    try {
      do {
        again.current = false
        await queryClient.invalidateQueries({
          queryKey: [K.collaudo, "missioni"],
        })
      } while (again.current)
    } finally {
      running.current = false
    }
  }, [queryClient])
  return { missions, git, refresh }
}
