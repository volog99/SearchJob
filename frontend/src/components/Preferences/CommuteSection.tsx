// Preferenze del tragitto (spec Tragitto reale §3): tutte facoltative.
import { useQuery } from "@tanstack/react-query"
import { useEffect, useState } from "react"

import { JobsService, type Preferences } from "@/client"
import {
  formatNumberInput,
  rangeError,
  typedNumber,
} from "@/components/Settings/numberInput"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { formatDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"

type NumKey =
  | "fuel_per_100km"
  | "fuel_price"
  | "transit_pass_eur"
  | "tolls_parking_eur"
  | "work_days_month"

/** Campo numerico con la virgola: il testo resta com'è mentre si scrive («1,» non diventa «1»). */
export function NumberField({
  id,
  label,
  hint,
  value,
  onChange,
  min,
  max,
}: {
  id: string
  label: string
  hint?: string
  value: number | null | undefined
  onChange: (v: number | null) => void
  /** Limiti: un valore fuori non si salva (il server lo rifiuterebbe) e il motivo compare sotto il campo. */
  min?: number
  max?: number
}) {
  const [text, setText] = useState(formatNumberInput(value))
  useEffect(() => setText(formatNumberInput(value)), [value])
  const typed = typedNumber(text, value)
  const error = rangeError(typed, min, max)
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        inputMode="decimal"
        className="w-40"
        placeholder={hint}
        value={text}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-errore` : undefined}
        onChange={(e) => {
          setText(e.target.value)
          const next = typedNumber(e.target.value, value)
          if (!rangeError(next, min, max)) onChange(next)
        }}
      />
      {error && (
        <span id={`${id}-errore`} className="text-xs text-destructive">
          {error}
        </span>
      )}
    </div>
  )
}

export default function CommuteSection({
  prefs,
  set,
}: {
  prefs: Preferences
  set: (patch: Partial<Preferences>) => void
}) {
  const mode = prefs.commute_mode ?? ""
  const prices = useQuery({
    queryKey: [K.fuelPrices],
    queryFn: () => JobsService.fuelPrices().then((r) => r.data),
    staleTime: 3_600_000,
  })
  const fuelType = prefs.fuel_type ?? "benzina"
  const avg = (prices.data ?? []).find((p) => p.fuel === fuelType)
  const unit = fuelType === "metano" ? "€/kg" : "€/l"
  const priceHint = avg
    ? `vuoto = media nazionale ${avg.price.toLocaleString("it-IT")} ${unit} (MASE, ${formatDate(avg.week)})`
    : fuelType === "elettrico"
      ? "es. 0,30 €/kWh"
      : "es. 2,00"
  const field = (key: NumKey, label: string, hint?: string) => (
    <NumberField
      id={`tragitto-${key}`}
      label={label}
      hint={hint}
      value={prefs[key] as number | null | undefined}
      onChange={(v) => set({ [key]: v })}
    />
  )
  return (
    <Card>
      <CardHeader>
        <CardTitle>Tragitto</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <p className="text-xs text-muted-foreground">
          Servono per il tempo di viaggio e il netto reale (netto meno il costo
          del tragitto). Tutti facoltativi.
        </p>
        <div className="flex flex-wrap gap-4">
          <div className="flex flex-col gap-1">
            <Label htmlFor="tragitto-mezzo">Mezzo abituale</Label>
            <select
              id="tragitto-mezzo"
              className="h-9 rounded-md border bg-background px-2"
              value={mode}
              onChange={(e) =>
                set({
                  commute_mode: (e.target.value ||
                    null) as Preferences["commute_mode"],
                })
              }
            >
              <option value="">Non indicato (auto)</option>
              <option value="auto">Auto</option>
              <option value="mezzi">Mezzi pubblici (stima)</option>
              <option value="bici">Bici</option>
              <option value="piedi">A piedi</option>
            </select>
          </div>
          <div className="flex flex-col gap-1">
            <Label htmlFor="tragitto-minuti">Entro</Label>
            <select
              id="tragitto-minuti"
              className="h-9 rounded-md border bg-background px-2"
              value={prefs.max_travel_minutes ?? ""}
              onChange={(e) =>
                set({
                  max_travel_minutes: e.target.value
                    ? Number(e.target.value)
                    : null,
                })
              }
            >
              <option value="">Qualsiasi tempo</option>
              <option value="15">15 minuti</option>
              <option value="30">30 minuti</option>
              <option value="45">45 minuti</option>
              <option value="60">1 ora</option>
            </select>
          </div>
        </div>
        <div className="flex flex-wrap gap-4">
          {(mode === "" || mode === "auto") && (
            <>
              <div className="flex flex-col gap-1">
                <Label htmlFor="tragitto-carburante">Carburante</Label>
                <select
                  id="tragitto-carburante"
                  className="h-9 rounded-md border bg-background px-2"
                  value={prefs.fuel_type ?? ""}
                  onChange={(e) =>
                    set({
                      fuel_type: (e.target.value ||
                        null) as Preferences["fuel_type"],
                    })
                  }
                >
                  <option value="">Benzina</option>
                  <option value="gasolio">Gasolio</option>
                  <option value="gpl">GPL</option>
                  <option value="metano">Metano</option>
                  <option value="elettrico">Elettrico</option>
                </select>
              </div>
              {field(
                "fuel_per_100km",
                fuelType === "elettrico"
                  ? "Consumo (kWh ogni 100 km)"
                  : "Consumo (litri ogni 100 km)",
                "es. 6",
              )}
              {field(
                "fuel_price",
                `Prezzo (${fuelType === "elettrico" ? "€/kWh" : unit})`,
                priceHint,
              )}
              {field("tolls_parking_eur", "Pedaggi e parcheggio (€/mese)")}
            </>
          )}
          {mode === "mezzi" &&
            field("transit_pass_eur", "Abbonamento (€/mese)", "es. 45")}
          {field("work_days_month", "Giorni lavorativi al mese", "21")}
        </div>
      </CardContent>
    </Card>
  )
}
