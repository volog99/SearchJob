// Valuta degli stipendi: un menu con le valute valide (mai un codice scritto a mano) e il cambio scritto dall'utente.
import type { Preferences } from "@/client"
import { NumberField } from "@/components/Preferences/CommuteSection"
import { Label } from "@/components/ui/label"
import { romeDay } from "@/lib/dates"

export const CURRENCIES: [string, string][] = [
  ["EUR", "EUR · €"],
  ["CHF", "CHF · franco svizzero"],
  ["GBP", "GBP · £"],
  ["USD", "USD · $"],
]

export function CurrencyField({
  prefs,
  set,
}: {
  prefs: Preferences
  set: (patch: Partial<Preferences>) => void
}) {
  const current = prefs.currency ?? "EUR"
  // una valuta già salvata e fuori dall'elenco resta scelta, non sparisce
  const options = CURRENCIES.some(([code]) => code === current)
    ? CURRENCIES
    : [...CURRENCIES, [current, current] as [string, string]]
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <Label htmlFor="valuta">Valuta degli stipendi</Label>
        <select
          id="valuta"
          className="h-9 w-60 rounded-md border bg-background px-2 text-sm"
          value={current}
          onChange={(e) => {
            const code = e.target.value
            set(
              code === "EUR"
                ? { currency: null, fx_rate: null, fx_date: null }
                : { currency: code },
            )
          }}
        >
          {options.map(([code, label]) => (
            <option key={code} value={code}>
              {label}
            </option>
          ))}
        </select>
        <span className="text-xs text-muted-foreground">
          Gli stipendi in un'altra valuta si convertono al cambio che scrivi
          qui, con la data.
        </span>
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
      {prefs.currency && prefs.fx_rate && prefs.fx_date && (
        <p className="text-xs text-muted-foreground">
          Cambio scritto da te il {prefs.fx_date}: non si aggiorna da solo.
        </p>
      )}
    </div>
  )
}
