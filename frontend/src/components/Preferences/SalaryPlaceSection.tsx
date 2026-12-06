// Preferenze: stipendio (minimo, massimo, unità), valuta e cambio. Zona e raggio sono in `ZoneSection.tsx`.
import type { Preferences } from "@/client"
import { CurrencyField } from "@/components/Preferences/CurrencyField"
import { minMaxError, typedNumber } from "@/components/Settings/numberInput"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"

export default function SalaryPlaceSection({
  prefs,
  set,
}: {
  prefs: Preferences
  set: (patch: Partial<Preferences>) => void
}) {
  const salaryError = minMaxError(prefs.salary_min, prefs.salary_max)
  return (
    <Card>
      <CardHeader>
        <CardTitle>Stipendio</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4 [&>*]:min-w-0">
        <div className="flex flex-wrap gap-2">
          <div className="flex w-32 flex-col gap-1">
            <Label htmlFor="smin">Minimo €</Label>
            <Input
              id="smin"
              inputMode="numeric"
              value={prefs.salary_min ?? ""}
              onChange={(e) =>
                set({
                  salary_min: typedNumber(e.target.value, prefs.salary_min),
                })
              }
            />
          </div>
          <div className="flex w-32 flex-col gap-1">
            <Label htmlFor="smax">Massimo €</Label>
            <Input
              id="smax"
              inputMode="numeric"
              value={prefs.salary_max ?? ""}
              aria-invalid={!!salaryError}
              aria-describedby={salaryError ? "smax-err" : undefined}
              onChange={(e) =>
                set({
                  salary_max: typedNumber(e.target.value, prefs.salary_max),
                })
              }
            />
            {salaryError && (
              <p
                id="smax-err"
                role="alert"
                className="text-xs text-destructive"
              >
                {salaryError}
              </p>
            )}
          </div>
          <div className="flex flex-col gap-1">
            <Label htmlFor="sunit">Unità</Label>
            <select
              id="sunit"
              className="h-9 rounded-md border bg-background px-2"
              value={prefs.salary_unit ?? "netto_mese"}
              onChange={(e) =>
                set({
                  salary_unit: e.target.value as Preferences["salary_unit"],
                })
              }
            >
              <option value="netto_mese">netti / mese</option>
              <option value="ral">lordi / anno (RAL)</option>
            </select>
          </div>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={prefs.include_no_salary ?? true}
            onChange={(e) => set({ include_no_salary: e.target.checked })}
          />
          Mostra anche annunci senza stipendio indicato
        </label>
        <CurrencyField prefs={prefs} set={set} />
      </CardContent>
    </Card>
  )
}
