// Nuova convocazione del centro per l'impiego o dei servizi sociali.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { ObligationsService, ProfileDataService } from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import { convocationHint } from "@/components/Common/disabledReasons"
import QuickChoices from "@/components/Common/QuickChoices"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { K, profileKey } from "@/lib/queryKeys"
import { handleError } from "@/utils"

export default function SummonsForm({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [form, setForm] = useState({ at: "", place: "", note: "" })
  // «CPI di <zona>» proposto dalla zona delle Preferenze (spec Fase 10 §10.4)
  const prefs = useQuery({
    queryKey: profileKey(profileId, "preferences"),
    queryFn: () =>
      ProfileDataService.dataGetPreferences({
        path: { profile_id: profileId },
      }).then((r) => r.data),
  })
  const zone = (prefs.data as { zone?: string } | undefined)?.zone
  const add = useMutation({
    mutationFn: () =>
      ObligationsService.addSummons({
        path: { profile_id: profileId },
        body: {
          at: form.at,
          place: form.place || null,
          note: form.note || null,
        },
      }),
    onSuccess: () => {
      setForm({ at: "", place: "", note: "" })
      showSuccessToast(
        "Convocazione aggiunta: ti ricordo 7 giorni, 1 giorno prima e il giorno stesso",
      )
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: [K.journal] })
      queryClient.invalidateQueries({ queryKey: [K.summons, profileId] })
    },
  })
  return (
    <div className="flex flex-wrap items-end gap-3">
      <div className="flex flex-col gap-1">
        <Label htmlFor="convocazione-data">Data e ora</Label>
        <Input
          id="convocazione-data"
          type="datetime-local"
          value={form.at}
          onChange={(e) => setForm({ ...form, at: e.target.value })}
        />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="convocazione-luogo">Luogo</Label>
        <Input
          id="convocazione-luogo"
          placeholder="es. CPI di Bergamo"
          value={form.place}
          onChange={(e) => setForm({ ...form, place: e.target.value })}
        />
        {zone && !form.place && (
          <QuickChoices
            label="Luoghi frequenti"
            choices={[`CPI di ${zone}`, `Agenzia per il lavoro di ${zone}`]}
            onPick={(place) => setForm({ ...form, place })}
          />
        )}
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="convocazione-nota">Nota</Label>
        <Input
          id="convocazione-nota"
          value={form.note}
          onChange={(e) => setForm({ ...form, note: e.target.value })}
        />
      </div>
      <div className="flex flex-col gap-1">
        <Button
          onClick={() => add.mutate()}
          disabled={!form.at || add.isPending}
          aria-describedby={
            convocationHint(form.at) ? "convocazione-hint" : undefined
          }
        >
          Aggiungi convocazione
        </Button>
        <DisabledHint
          id="convocazione-hint"
          reason={convocationHint(form.at)}
        />
        {form.at && new Date(form.at).getTime() < Date.now() && (
          <p className="text-xs text-warning" role="status">
            La data è già passata: la convocazione resta nel diario, senza
            promemoria.
          </p>
        )}
      </div>
    </div>
  )
}
