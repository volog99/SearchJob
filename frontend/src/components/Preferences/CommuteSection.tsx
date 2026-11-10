// Preferenze del tragitto (spec Tragitto reale §3): tutte facoltative.
import { useEffect, useState } from "react"

import type { Preferences } from "@/client"
import {
  formatNumberInput,
  typedNumber,
} from "@/components/Settings/numberInput"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"

type NumKey =
  | "fuel_per_100km"
  | "fuel_price"
  | "transit_pass_eur"
  | "tolls_parking_eur"
  | "work_days_month"

/** Campo numerico con la virgola: il testo resta com'è mentre si scrive («1,» non diventa «1»). */
function NumberField({
  id,
  label,
  hint,
  value,
  onChange,
}: {
  id: string
  label: string
  hint?: string
  value: number | null | undefined
  onChange: (v: number | null) => void
}) {
  const [text, setText] = useState(formatNumberInput(value))
  useEffect(() => setText(formatNumberInput(value)), [value])
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        inputMode="decimal"
        className="w-40"
        placeholder={hint}
        value={text}
        onChange={(e) => {
          setText(e.target.value)
          onChange(typedNumber(e.target.value, value))
        }}
      />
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
              {field("fuel_per_100km", "Consumo (litri ogni 100 km)", "es. 6")}
              {field(
                "fuel_price",
                "Prezzo carburante (€/l)",
                "media nazionale 2,00 (MASE 02/11/2026)",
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
