// Preferenze: dove si lavora (sede, ibrido, remoto), estero, livello e valuta (F42, C31, C32, C83, C84).
// Tutto facoltativo: un campo vuoto significa «nessun limite». I campi dipendenti compaiono solo se servono.
import type { Preferences } from "@/client"
import { NumberField } from "@/components/Preferences/CommuteSection"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { romeDay } from "@/lib/dates"

type Mode = "sede" | "ibrido" | "remoto"
type Hiring = "dipendente" | "estera" | "b2b"
type Level = "junior" | "intermedio" | "senior"

export const WORK_MODES: [Mode, string][] = [
  ["sede", "In sede"],
  ["ibrido", "Ibrido"],
  ["remoto", "Da remoto"],
]
export const HIRING: [Hiring, string][] = [
  ["dipendente", "Dipendente in Italia"],
  ["estera", "Azienda estera o EOR"],
  ["b2b", "Partita IVA (B2B)"],
]
export const LEVELS: [Level, string][] = [
  ["junior", "Junior"],
  ["intermedio", "Intermedio"],
  ["senior", "Senior"],
]

function Toggle<T extends string>({
  legend,
  options,
  value,
  onChange,
}: {
  legend: string
  options: [T, string][]
  value: T[]
  onChange: (v: T[]) => void
}) {
  return (
    <fieldset className="flex flex-wrap gap-2">
      <legend className="mb-1 text-sm font-medium">{legend}</legend>
      {options.map(([key, label]) => (
        <label
          key={key}
          className="flex min-h-9 cursor-pointer items-center gap-2 rounded-[4px] border px-3 text-[13px] text-foreground-secondary transition-colors duration-150 has-[:checked]:border-primary has-[:checked]:bg-primary-soft has-[:checked]:text-foreground"
        >
          <input
            type="checkbox"
            checked={value.includes(key)}
            onChange={(e) =>
              onChange(
                e.target.checked
                  ? [...value, key]
                  : value.filter((x) => x !== key),
              )
            }
          />
          {label}
        </label>
      ))}
    </fieldset>
  )
}

/** Elenco di nomi scritto con le virgole («Germania, Spagna»): il testo resta com'è finché si scrive. */
function CsvField({
  id,
  label,
  hint,
  value,
  onChange,
}: {
  id: string
  label: string
  hint: string
  value: string[]
  onChange: (v: string[]) => void
}) {
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        defaultValue={value.join(", ")}
        placeholder={hint}
        onBlur={(e) =>
          onChange(
            e.target.value
              .split(",")
              .map((x) => x.trim())
              .filter(Boolean),
          )
        }
      />
    </div>
  )
}

export default function WorkPlaceSection({
  prefs,
  set,
}: {
  prefs: Preferences
  set: (patch: Partial<Preferences>) => void
}) {
  const modes = (prefs.work_modes ?? []) as Mode[]
  const hiring = (prefs.hiring_types ?? []) as Hiring[]
  const remote = modes.includes("remoto")
  return (
    <Card data-testid="dove-si-lavora">
      <CardHeader>
        <CardTitle>Dove e come lavori</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <p className="text-xs text-muted-foreground">
          Nessuna casella = va bene ogni modo. Tutto facoltativo.
        </p>
        <Toggle
          legend="Dove vuoi lavorare"
          options={WORK_MODES}
          value={modes}
          onChange={(v) => set({ work_modes: v })}
        />
        {modes.includes("ibrido") && (
          <NumberField
            id="giorni-ufficio"
            label="Giorni in ufficio al massimo"
            hint="es. 2"
            min={0}
            max={5}
            value={prefs.office_days_max}
            onChange={(v) => set({ office_days_max: v })}
          />
        )}
        {remote && (
          <>
            <NumberField
              id="fuso-massimo"
              label="Differenza di fuso massima (ore)"
              hint="es. 3"
              min={0}
              max={12}
              value={prefs.tz_diff_max}
              onChange={(v) => set({ tz_diff_max: v })}
            />
            <CsvField
              id="paesi-azienda"
              label="Paesi dell'azienda"
              hint="es. Germania, Spagna (vuoto = tutti)"
              value={prefs.countries ?? []}
              onChange={(v) => set({ countries: v })}
            />
            <CsvField
              id="paesi-in-regola"
              label="Dove puoi lavorare in regola"
              hint="es. Italia, Germania"
              value={prefs.legal_countries ?? []}
              onChange={(v) => set({ legal_countries: v })}
            />
            <Toggle
              legend="Tipi di assunzione"
              options={HIRING}
              value={hiring}
              onChange={(v) => set({ hiring_types: v })}
            />
          </>
        )}
        {hiring.includes("b2b") && (
          <NumberField
            id="soglia-iva"
            label="Soglia della partita IVA (€ l'anno)"
            hint="es. 85000"
            min={0}
            value={prefs.vat_threshold}
            onChange={(v) => set({ vat_threshold: v })}
          />
        )}
        <div className="flex flex-col gap-1">
          <Label htmlFor="livello">Livello</Label>
          <select
            id="livello"
            className="h-9 w-48 rounded-md border bg-background px-2 text-sm"
            value={prefs.level ?? ""}
            onChange={(e) =>
              set({ level: (e.target.value || null) as Level | null })
            }
          >
            <option value="">Qualsiasi</option>
            {LEVELS.map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-wrap gap-4">
          <div className="flex flex-col gap-1">
            <Label htmlFor="valuta">Valuta degli stipendi</Label>
            <Input
              id="valuta"
              className="w-28"
              maxLength={3}
              placeholder="EUR"
              value={prefs.currency ?? ""}
              onChange={(e) =>
                set({
                  currency: /^[A-Za-z]{3}$/.test(e.target.value)
                    ? e.target.value.toUpperCase()
                    : null,
                })
              }
            />
          </div>
          {prefs.currency && prefs.currency !== "EUR" && (
            <NumberField
              id="cambio"
              label={`Cambio (€ per 1 ${prefs.currency})`}
              hint="es. 0,92"
              min={0.0001}
              value={prefs.fx_rate}
              onChange={(v) =>
                set({ fx_rate: v, fx_date: v ? romeDay(new Date()) : null })
              }
            />
          )}
        </div>
        {prefs.currency && prefs.fx_rate && prefs.fx_date && (
          <p className="text-xs text-muted-foreground">
            Cambio scritto da te il {prefs.fx_date}: non si aggiorna da solo.
          </p>
        )}
      </CardContent>
    </Card>
  )
}
