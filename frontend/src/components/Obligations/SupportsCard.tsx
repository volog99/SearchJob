// Sostegni NASpI e ADI con le loro date (spec Obblighi del disoccupato §3); salvataggio automatico.
import { useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { ObligationsService, type Support } from "@/client"
import SaveIndicator from "@/components/Common/SaveIndicator"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useAutosave from "@/hooks/useAutosave"
import { K } from "@/lib/queryKeys"

const KINDS: { kind: "naspi" | "adi"; label: string }[] = [
  { kind: "naspi", label: "NASpI" },
  { kind: "adi", label: "ADI (Assegno di inclusione)" },
]
const DATES: Record<string, [string, string][]> = {
  naspi: [
    ["domanda", "Domanda presentata il"],
    ["inizio", "Inizio della prestazione"],
    ["psp", "Patto di servizio firmato il"],
    ["fine", "Fine del sostegno"],
  ],
  adi: [
    ["domanda", "Domanda presentata il"],
    ["pad", "PAD del nucleo firmato il"],
    ["attivabile", "Dichiarato «attivabile» il"],
    ["psp", "Patto di servizio firmato il"],
    ["servizi_sociali", "Ultimo incontro con i servizi sociali"],
    ["rinnovo", "Domanda di rinnovo"],
    ["fine", "Fine del sostegno"],
  ],
}

export default function SupportsCard({
  profileId,
  value,
}: {
  profileId: string
  value: Support[]
}) {
  const queryClient = useQueryClient()
  const [draft, setDraftState] = useState<Support[]>(value)
  // si salva da solo poco dopo l'ultima modifica, come le Preferenze (G30): niente «Salva sostegni»
  const auto = useAutosave(async (json) => {
    await ObligationsService.putSupports({
      path: { profile_id: profileId },
      body: JSON.parse(json) as Support[],
    })
    for (const key of [K.supports, K.obligations])
      queryClient.invalidateQueries({ queryKey: [key] })
  }, 600)
  const setDraft = (next: Support[]) => {
    setDraftState(next)
    auto.change(JSON.stringify(next))
  }
  const find = (k: string) => draft.find((s) => s.kind === k)
  const toggle = (k: "naspi" | "adi") =>
    setDraft(
      find(k) ? draft.filter((s) => s.kind !== k) : [...draft, { kind: k }],
    )
  const setDate = (k: string, field: string, v: string) =>
    setDraft(
      draft.map((s) => (s.kind === k ? { ...s, [field]: v || null } : s)),
    )
  return (
    <Card data-testid="sostegni">
      <CardHeader>
        <CardTitle>Sostegni attivi</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {KINDS.map(({ kind, label }) => (
          <div key={kind} className="flex flex-col gap-2">
            <label className="flex min-h-11 items-center gap-2 font-medium">
              <input
                type="checkbox"
                checked={Boolean(find(kind))}
                onChange={() => toggle(kind)}
              />
              {label}
            </label>
            {find(kind) && (
              <div className="flex flex-wrap gap-3 pl-6">
                {DATES[kind].map(([field, text]) => (
                  <div key={field} className="flex flex-col gap-1">
                    <Label htmlFor={`${kind}-${field}`}>{text}</Label>
                    <Input
                      id={`${kind}-${field}`}
                      type="date"
                      className="w-44"
                      value={
                        ((find(kind) as Record<string, unknown>)?.[
                          field
                        ] as string) ?? ""
                      }
                      onChange={(e) => setDate(kind, field, e.target.value)}
                    />
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
        <SaveIndicator status={auto.state} onRetry={() => auto.flush()} />
      </CardContent>
    </Card>
  )
}
