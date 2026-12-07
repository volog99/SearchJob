// Gli apprendimenti del profilo (uno per fonte): servono alle righe di Fonti e al numero nella barra laterale.
import { useQuery } from "@tanstack/react-query"

import { type LearnOut, SourcesService } from "@/client"
import { K } from "@/lib/queryKeys"
import { isFinal } from "./learnState"

export function useProfileLearning(profileId: string) {
  return useQuery({
    queryKey: [K.learning, profileId],
    queryFn: () =>
      SourcesService.profileLearning({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(profileId),
    // 30 s di norma, 5 s se qualcosa sta ancora imparando; un errore di rete non si vede (niente tondino)
    refetchInterval: (q) =>
      q.state.data?.some((l) => !isFinal(l.status)) ? 5000 : 30000,
    meta: { errorToast: false },
  })
}

/** Per fonte: l'apprendimento in corso o l'ultimo. */
export function learningBySource(data: LearnOut[] | undefined) {
  return new Map((data ?? []).map((l) => [l.source_id, l]))
}

/** Quante fonti aspettano una risposta: il numero nella barra laterale. */
export function attentionCount(data: LearnOut[] | undefined): number {
  return (data ?? []).filter((l) => l.needs_attention).length
}
