// Supporto Formazione e Lavoro (lavori rimandati R4): spostato dalle Preferenze agli Obblighi. I dati restano nelle
// preferenze del profilo (`sfl_attivo`, `sfl_ultima_conferma`); si salvano subito a ogni modifica.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { type Preferences, ProfileDataService } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { profileKey } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const PERIOD_DAYS = 90 // conferma su SIISL ogni 90 giorni

export function nextConfirmation(
  last: string | null | undefined,
): string | null {
  if (!last) return null
  const d = new Date(`${last}T12:00:00`)
  if (Number.isNaN(d.getTime())) return null
  d.setDate(d.getDate() + PERIOD_DAYS)
  return d.toLocaleDateString("it-IT")
}

export default function SflCard({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const key = profileKey(profileId, "preferences")
  const { data } = useQuery({
    queryKey: key,
    queryFn: () =>
      ProfileDataService.dataGetPreferences({
        path: { profile_id: profileId },
      }).then((r) => r.data),
  })
  const [local, setLocal] = useState<Partial<Preferences>>({}) // la scelta si vede subito
  const save = useMutation({
    // in fila: ogni scrittura riporta tutte le preferenze, una più vecchia arrivata dopo cancellerebbe la nuova
    scope: { id: key.join("/") },
    mutationFn: (patch: Partial<Preferences>) =>
      ProfileDataService.dataPutPreferences({
        path: { profile_id: profileId },
        body: { ...(data ?? {}), ...local, ...patch }, // si riscrivono tutte le preferenze: le altre restano
      }),
    onError: handleError.bind(showErrorToast),
    onSettled: () => queryClient.invalidateQueries({ queryKey: key }),
  })
  if (!data) return null
  const view = { ...data, ...local }
  const change = (patch: Partial<Preferences>) => {
    setLocal((l) => ({ ...l, ...patch }))
    save.mutate(patch)
  }
  const next = nextConfirmation(view.sfl_ultima_conferma)
  return (
    <Card data-testid="sfl">
      <CardHeader>
        <CardTitle>Supporto Formazione e Lavoro</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        <label className="flex min-h-11 items-center gap-2 font-medium">
          <input
            type="checkbox"
            checked={view.sfl_attivo ?? false}
            onChange={(e) => change({ sfl_attivo: e.target.checked })}
          />
          Ricevo il Supporto Formazione e Lavoro (promemoria per la conferma su
          SIISL ogni {PERIOD_DAYS} giorni)
        </label>
        {view.sfl_attivo && (
          <div className="flex flex-col gap-1 pl-6">
            <Label htmlFor="sfl-ultima">
              Data dell'ultima conferma su SIISL
            </Label>
            <Input
              id="sfl-ultima"
              type="date"
              className="w-44"
              value={view.sfl_ultima_conferma ?? ""}
              onChange={(e) =>
                change({ sfl_ultima_conferma: e.target.value || null })
              }
            />
            {next && (
              <p data-testid="sfl-scadenza">
                Prossima conferma entro il <b>{next}</b>
              </p>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
