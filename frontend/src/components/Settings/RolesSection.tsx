import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { AiService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

const LEVELS = [
  {
    id: "economico",
    title: "Economico",
    hint: "Modelli veloci e locali dove possibile",
  },
  {
    id: "bilanciato",
    title: "Bilanciato",
    hint: "Consigliato: qualità alta, costi bassi",
  },
  {
    id: "qualita",
    title: "Massima qualità",
    hint: "Modelli migliori per ogni ruolo",
  },
] as const

export default function RolesSection() {
  const queryClient = useQueryClient()
  const level = useQuery({
    queryKey: ["ai", "level"],
    queryFn: () => AiService.getLevel().then((r) => r.data),
  })
  const roles = useQuery({
    queryKey: ["ai", "roles"],
    queryFn: () => AiService.listRoleSettings().then((r) => r.data),
  })
  const setLevel = useMutation({
    mutationFn: (value: (typeof LEVELS)[number]["id"]) =>
      AiService.setLevel({ body: { level: value } }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["ai"] }),
  })

  return (
    <Card>
      <CardHeader>
        <CardTitle>Ruoli AI</CardTitle>
        <p className="text-sm text-muted-foreground">
          Ogni ruolo è già configurato. Scegli il livello: il modello giusto
          viene scelto in automatico.
        </p>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <fieldset className="grid gap-2 sm:grid-cols-3">
          <legend className="sr-only">Livello</legend>
          {LEVELS.map((l) => {
            const active = level.data?.level === l.id
            return (
              <label
                key={l.id}
                className={`cursor-pointer rounded-lg border p-3 ${active ? "border-primary ring-2 ring-primary/30" : ""}`}
              >
                <input
                  type="radio"
                  name="livello"
                  className="mr-2"
                  checked={active}
                  onChange={() => setLevel.mutate(l.id)}
                />
                <span className="font-medium">{l.title}</span>
                <div className="text-xs text-muted-foreground">{l.hint}</div>
              </label>
            )
          })}
        </fieldset>
        <details>
          <summary className="cursor-pointer text-sm font-medium">
            Avanzate · dettaglio per ruolo
          </summary>
          <div className="mt-3 flex flex-col divide-y">
            {(roles.data ?? []).map((r) => (
              <div
                key={r.role}
                className="flex flex-wrap items-center justify-between gap-2 py-3"
              >
                <div>
                  <div className="font-medium">{r.role}</div>
                  <div className="text-sm text-muted-foreground">
                    {r.description}
                  </div>
                </div>
                <div className="text-sm">
                  {r.recommendation.best ? (
                    <Badge variant="secondary">
                      ★ {r.recommendation.best.id}
                    </Badge>
                  ) : null}
                  <div className="text-muted-foreground">
                    {r.recommendation.reason}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </details>
      </CardContent>
    </Card>
  )
}
