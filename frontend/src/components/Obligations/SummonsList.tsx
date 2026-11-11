import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { ObligationsService, type Summons } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDateTime, serverDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const isPast = (at: string) => serverDate(at).getTime() < Date.now()

/** Stato in parole: fatta, da segnare (passata e non fatta) o programmata. */
const stateOf = (s: Summons) =>
  s.done
    ? { text: "fatta", variant: "secondary" as const }
    : isPast(s.at)
      ? { text: "da segnare", variant: "destructive" as const }
      : { text: "programmata", variant: "outline" as const }

/** Convocazioni salvate (CPI, agenzie): data di Roma, luogo e stato; si segnano fatte. */
export default function SummonsList({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const list = useQuery({
    queryKey: [K.summons, profileId],
    queryFn: () =>
      ObligationsService.listSummons({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const toggle = useMutation({
    mutationFn: (id: string) =>
      ObligationsService.summonsDone({ path: { summons_id: id } }),
    onSuccess: (r) =>
      showSuccessToast(
        r.data?.done
          ? "Convocazione segnata come fatta"
          : "Convocazione di nuovo programmata",
      ),
    onError: handleError.bind(showErrorToast),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.summons, profileId] }),
  })
  const rows = list.data ?? []
  if (!rows.length)
    return (
      <p className="text-sm text-muted-foreground" data-testid="convocazioni">
        Nessuna convocazione salvata. Quando il CPI o un'agenzia ti chiama,
        scegli data e ora qui sotto e premi «Aggiungi convocazione»: ti ricordo
        l'appuntamento.
      </p>
    )
  return (
    <ul className="flex flex-col gap-2 text-sm" data-testid="convocazioni">
      {rows.map((s) => {
        const state = stateOf(s)
        return (
          <li
            key={s.id}
            className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-md border px-3 py-2"
          >
            <span className="font-medium">{formatDateTime(s.at)}</span>
            <span>{s.place || "Luogo non indicato"}</span>
            {s.note && <span className="text-muted-foreground">{s.note}</span>}
            <Badge variant={state.variant}>{state.text}</Badge>
            <Button
              size="sm"
              variant="outline"
              className="ml-auto"
              disabled={toggle.isPending || !s.id}
              onClick={() => s.id && toggle.mutate(s.id)}
            >
              {s.done ? "Annulla «fatta»" : "Segna fatta"}
            </Button>
          </li>
        )
      })}
    </ul>
  )
}
