import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { AxiosError } from "axios"
import { useState } from "react"

import { AppSettingsService, type LimitsIn, type LimitsOut } from "@/client"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Switch } from "@/components/ui/switch"
import useAuth from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

type Key = keyof LimitsOut
const SWITCHES: [Key, string][] = [
  [
    "moderate_rate",
    "Ritmo moderato (una richiesta ogni pochi secondi per sito)",
  ],
  ["confirm_cost", "Conferma del costo AI (ricette, recensioni, ripiego AI)"],
  ["respect_robots", "Rispetto di robots.txt e dei termini dei siti"],
  ["blocked_list", "Lista dei portali che vietano la lettura"],
]

/** Impostazioni → Fonti annunci → Limiti (spec Fonti intelligenti §8). */
export default function LimitsSection() {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [pending, setPending] = useState<{ body: LimitsIn; warning: string }>()
  const limits = useQuery({
    queryKey: [K.sourcesLimits],
    queryFn: () => AppSettingsService.readLimits().then((r) => r.data),
  })
  const save = useMutation({
    mutationFn: (body: LimitsIn) => AppSettingsService.putLimits({ body }),
    onSuccess: () => {
      setPending(undefined)
      showSuccessToast("Limiti salvati")
      queryClient.invalidateQueries({ queryKey: [K.sourcesLimits] })
    },
    onError: (err: Error, body) => {
      if (err instanceof AxiosError && err.response?.status === 409) {
        setPending({ body, warning: String(err.response.data?.detail ?? "") })
        return
      }
      handleError.bind(showErrorToast)(err)
    },
  })
  if (!limits.data) return null
  return (
    <Card>
      <CardHeader>
        <CardTitle>Fonti annunci · Limiti</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        {SWITCHES.map(([key, label]) => (
          <div key={key} className="flex items-center gap-2">
            <Switch
              id={`limite-${key}`}
              aria-label={label}
              checked={Boolean(limits.data[key])}
              disabled={!user?.is_superuser || save.isPending}
              onCheckedChange={(on) => save.mutate({ [key]: on })}
            />
            <label htmlFor={`limite-${key}`}>{label}</label>
          </div>
        ))}
        <p className="text-muted-foreground">
          Sempre attivi: blocco degli indirizzi della rete di casa e limiti
          delle API.
        </p>
        {pending && (
          <Alert variant="destructive" data-testid="avviso-limiti">
            <AlertDescription className="flex flex-col gap-2">
              <span>{pending.warning}</span>
              <span className="flex gap-2">
                <Button
                  size="sm"
                  variant="destructive"
                  onClick={() =>
                    save.mutate({ ...pending.body, conferma: true })
                  }
                >
                  Confermo, spegni
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setPending(undefined)}
                >
                  Annulla
                </Button>
              </span>
            </AlertDescription>
          </Alert>
        )}
      </CardContent>
    </Card>
  )
}
