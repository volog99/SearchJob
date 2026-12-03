// Preferenze: stipendio (minimo, massimo, unità), zona e raggio.
import type { Preferences } from "@/client"
import ZonePicker from "@/components/Common/ZonePicker"
import { minMaxError, typedNumber } from "@/components/Settings/numberInput"
import { Button } from "@/components/ui/button"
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
        <CardTitle>Stipendio e luogo</CardTitle>
      </CardHeader>
      <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 [&>*]:min-w-0">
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
        <div className="flex flex-col gap-1">
          <Label htmlFor="zona">Zona (comune)</Label>
          <div className="flex gap-2">
            <div className="flex-1">
              <ZonePicker
                id="zona"
                value={prefs.zone}
                onChange={(zone) => set({ zone })}
              />
            </div>
            {prefs.zone && (
              <Button
                variant="ghost"
                onClick={() => set({ zone: null, radius_km: null })}
              >
                Togli
              </Button>
            )}
          </div>
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="raggio">Raggio</Label>
          <select
            id="raggio"
            className="h-9 rounded-md border bg-background px-2"
            value={prefs.radius_km ?? ""}
            disabled={!prefs.zone}
            title={prefs.zone ? undefined : "Scegli prima una zona"}
            onChange={(e) =>
              set({ radius_km: typedNumber(e.target.value, prefs.radius_km) })
            }
          >
            <option value="">Ovunque</option>
            <option value="10">+ 10 km</option>
            <option value="30">+ 30 km</option>
            <option value="50">+ 50 km</option>
          </select>
        </div>
      </CardContent>
    </Card>
  )
}
