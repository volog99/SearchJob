// Scelta iniziale del provider (spec Provider AI liberi §6): con quale AI leggere foto e siti. Solo per
// l'amministratore (il server manda un elenco vuoto agli altri); compare finché un ruolo resta da scegliere.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import {
  AiService,
  type FirstChoiceOption,
  type FirstChoiceOut,
} from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

export const firstChoiceQuery = {
  queryKey: [K.ai, "first-choice"],
  queryFn: () => AiService.getFirstChoice().then((r) => r.data ?? []),
}

/** I ruoli ancora da scegliere: vuoto = niente da chiedere (anche senza nessun modello collegato). */
export const pendingChoices = (list: FirstChoiceOut[] | undefined) =>
  (list ?? []).filter((c) => !c.chosen && c.options.length > 0)

const keyOf = (o: FirstChoiceOption) => `${o.connection_id}|${o.model}`

function optionLabel(o: FirstChoiceOption) {
  return `${o.connection_label} · ${o.model} — ${o.local ? "sul PC" : "cloud, pseudonimizzato"}`
}

export default function FirstChoiceCard({ onDone }: { onDone?: () => void }) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const list = useQuery(firstChoiceQuery)
  const pending = pendingChoices(list.data)
  const [picked, setPicked] = useState<Record<string, string>>({})
  const choiceFor = (c: FirstChoiceOut) =>
    picked[c.role] ??
    (c.recommended ? keyOf(c.recommended) : keyOf(c.options[0]))
  const save = useMutation({
    mutationFn: async () => {
      for (const c of pending) {
        const o = c.options.find((x) => keyOf(x) === choiceFor(c))
        if (!o) continue
        await AiService.setRole({
          path: { role: c.role },
          body: {
            mode: "fisso",
            connection_id: o.connection_id,
            model: o.model,
          },
        })
      }
    },
    onSuccess: () => onDone?.(),
    onError: handleError.bind(showErrorToast),
    onSettled: () => queryClient.invalidateQueries({ queryKey: [K.ai] }),
  })
  if (pending.length === 0) return null

  return (
    <Card data-testid="scelta-iniziale-ai">
      <CardHeader>
        <CardTitle>Con quale AI leggere foto e siti</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <p className="text-sm text-muted-foreground">
          Finché non scegli, queste letture restano sul PC. Con un modello in
          cloud i testi partono pseudonimizzati; i documenti d'identità chiedono
          sempre conferma.
        </p>
        {pending.map((c) => (
          <fieldset key={c.role} className="flex flex-col gap-2">
            <legend className="font-medium">{c.label}</legend>
            <p className="text-sm text-muted-foreground">{c.functions}</p>
            {c.options.map((o) => (
              <label key={keyOf(o)} className="flex items-center gap-2 text-sm">
                <input
                  type="radio"
                  name={`scelta-${c.role}`}
                  checked={choiceFor(c) === keyOf(o)}
                  onChange={() =>
                    setPicked((p) => ({ ...p, [c.role]: keyOf(o) }))
                  }
                />
                {optionLabel(o)}
                {c.recommended && keyOf(c.recommended) === keyOf(o) && (
                  <span className="text-xs text-success">consigliato</span>
                )}
              </label>
            ))}
          </fieldset>
        ))}
        <div>
          <Button onClick={() => save.mutate()} disabled={save.isPending}>
            Salva la scelta
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}
