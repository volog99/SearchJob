// Stima del costo di un pulsante AI prima del clic (lavori rimandati R2): «gratis, sul PC», «circa 2 centesimi»…
import { useQuery } from "@tanstack/react-query"

import { AiService } from "@/client"
import { K } from "@/lib/queryKeys"

function useEstimate(role: string, calls: number) {
  return useQuery({
    queryKey: [K.aiEstimate, role, calls],
    queryFn: () =>
      AiService.readEstimate({ query: { role, calls } }).then((r) => r.data),
    staleTime: 60_000,
  }).data
}

/** Testo della stima per `role` (× `calls` chiamate); vuoto finché non arriva. */
export function useAiCost(role: string, calls = 1): string {
  return useEstimate(role, calls)?.text ?? ""
}

/** `false` solo quando si sa che per `role` non c'è un'AI collegata; finché la stima non arriva è `true`. */
export function useAiReady(role: string): boolean {
  return useEstimate(role, 1)?.available !== false
}

/** La stima letta al momento (per i testi delle conferme); null se l'AI non è collegata o la stima non arriva. */
export async function costOf(role: string, calls = 1): Promise<string | null> {
  try {
    const r = await AiService.readEstimate({ query: { role, calls } })
    return r.data.available ? r.data.text : null
  } catch {
    return null
  }
}

/** Accanto a un pulsante AI: «(costo: circa 1 centesimo)». */
export default function AiCost({
  aiRole,
  calls = 1,
}: {
  aiRole: string // non «role»: biome lo prenderebbe per un ruolo ARIA e lo toglierebbe
  calls?: number
}) {
  const text = useAiCost(aiRole, calls)
  if (!text) return null
  return (
    <span className="text-xs text-muted-foreground" data-testid="costo-ai">
      Costo: {text}
    </span>
  )
}
