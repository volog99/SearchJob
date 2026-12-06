// Preferenze: contratti e orari accettati (nessuna casella = tutti).
import type { Preferences } from "@/client"
import { Checks } from "@/components/Preferences/PrefsFields"
import { VatThreshold } from "@/components/Preferences/WorkPlaceSection"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { CONTRACTS, SCHEDULES } from "@/lib/workOptions"

export default function ContractSection({
  prefs,
  set,
}: {
  prefs: Preferences
  set: (patch: Partial<Preferences>) => void
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Contratto e orario</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <p className="text-xs text-muted-foreground">
          Nessuna casella selezionata = vanno bene tutti.
        </p>
        <Checks
          legend="Contratto"
          options={CONTRACTS}
          value={prefs.contracts ?? []}
          onChange={(v) => set({ contracts: v })}
        />
        <Checks
          legend="Orario"
          options={SCHEDULES}
          value={prefs.schedules ?? []}
          onChange={(v) => set({ schedules: v })}
        />
        <VatThreshold prefs={prefs} set={set} />
      </CardContent>
    </Card>
  )
}
