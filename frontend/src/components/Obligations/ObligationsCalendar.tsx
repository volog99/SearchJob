// Calendario degli obblighi: righe da fare, fatte e in ritardo, con il segno «fatto».
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { type ObligationDue, ObligationsService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate, overdueText, romeDay } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const STATE: Record<string, [string, "secondary" | "outline" | "destructive"]> =
  {
    da_fare: ["da fare", "outline"],
    fatto: ["fatto", "secondary"],
    in_ritardo: ["in ritardo", "destructive"],
  }

export default function ObligationsCalendar({
  profileId,
  rows,
}: {
  profileId: string
  rows: ObligationDue[]
}) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const toggle = useMutation({
    mutationFn: (d: ObligationDue) => {
      const body = {
        kind: d.kind as "naspi" | "adi",
        key: d.key,
        due_on: d.due_on,
      }
      const path = { profile_id: profileId }
      return d.state === "fatto"
        ? ObligationsService.undoDone({ path, body })
        : ObligationsService.markDone({ path, body })
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.obligations] }),
  })
  if (!rows.length)
    return (
      <p className="text-sm text-muted-foreground">
        Nessuna scadenza: attiva un sostegno e inserisci la data della domanda.
      </p>
    )
  return (
    <div className="overflow-x-auto rounded-lg border">
      {/* sotto md ogni riga diventa un blocco a capo: niente scorrimento interno (G4) */}
      <table className="w-full text-sm md:min-w-[640px]">
        <thead className="max-md:hidden">
          <tr className="border-b text-left text-[12px] font-medium tracking-wide text-muted-foreground uppercase">
            <th className="p-3">Obbligo</th>
            <th className="p-3">Entro</th>
            <th className="p-3">Dove</th>
            <th className="p-3">Stato</th>
            <th className="p-3" />
          </tr>
        </thead>
        <tbody className="max-md:block">
          {rows.map((d) => (
            <tr
              key={`${d.kind}-${d.key}-${d.due_on}`}
              className="h-11 border-b max-md:flex max-md:h-auto max-md:flex-wrap max-md:items-center max-md:gap-x-2 max-md:px-2 max-md:py-2 [&>td]:max-md:p-1"
            >
              <td className="p-3 max-md:w-full">
                <b className="font-medium">{d.title}</b>
                <a
                  href={d.source}
                  target="_blank"
                  rel="noreferrer"
                  className="block text-xs underline touch:py-2.5"
                >
                  fonte ufficiale
                </a>
                {d.uncertain && (
                  <span className="block text-xs text-warning">
                    stima: verifica con il CPI o il CAF
                  </span>
                )}
              </td>
              <td className="p-3">
                {formatDate(d.due_on)}
                {d.state !== "fatto" &&
                  overdueText(d.due_on, romeDay(new Date())) && (
                    <span className="block text-xs text-destructive">
                      {overdueText(d.due_on, romeDay(new Date()))}
                    </span>
                  )}
              </td>
              <td className="p-3 text-muted-foreground">{d.where}</td>
              <td className="p-3">
                <Badge variant={STATE[d.state][1]}>{STATE[d.state][0]}</Badge>
              </td>
              <td className="p-3">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={toggle.isPending}
                  onClick={() => toggle.mutate(d)}
                >
                  {d.state === "fatto" ? "Annulla" : "Segna fatto"}
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
