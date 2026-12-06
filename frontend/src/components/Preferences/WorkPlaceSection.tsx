// Preferenze: modo di lavorare (sede, ibrido, remoto), lavoro da remoto e all'estero, livello (F42, C31, C32, C83, C84).
// Tutto facoltativo: un campo vuoto significa «nessun limite». I campi dipendenti compaiono solo se servono.
// Un dato ha un posto solo: «Dove vuoi lavorare» sta in `ZoneSection` (con la zona), il resto del remoto qui.
import type { Preferences } from "@/client"
import { NumberField } from "@/components/Preferences/CommuteSection"
import { Chips } from "@/components/Preferences/PrefsFields"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"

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

type SectionProps = {
  prefs: Preferences
  set: (patch: Partial<Preferences>) => void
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
        // il testo si rilegge solo se il valore salvato cambia da fuori (preferenze arrivate in ritardo)
        key={value.join(", ")}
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

/** «Dove vuoi lavorare» (pastiglie) e, se ibrido, i giorni in ufficio. */
export function WorkModes({ prefs, set }: SectionProps) {
  const modes = (prefs.work_modes ?? []) as Mode[]
  return (
    <div className="flex flex-col gap-3">
      <Chips
        legend="Dove vuoi lavorare"
        options={WORK_MODES}
        value={modes}
        onChange={(v) => set({ work_modes: v })}
      />
      <p className="text-xs text-muted-foreground">
        Nessuna scelta = va bene ogni modo, senza punti in più o in meno.
        {modes.includes("remoto")
          ? ""
          : " Con «Da remoto» compaiono fuso, paesi e contratti esteri."}
      </p>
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
    </div>
  )
}

/** Lavoro da remoto e all'estero: compare solo se si sceglie «Da remoto». */
export function RemoteSection({ prefs, set }: SectionProps) {
  const modes = (prefs.work_modes ?? []) as Mode[]
  if (!modes.includes("remoto")) return null
  return (
    <Card data-testid="lavoro-remoto">
      <CardHeader>
        <CardTitle>Lavoro da remoto e all'estero</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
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
        <Chips
          legend="Tipi di assunzione"
          options={HIRING}
          value={(prefs.hiring_types ?? []) as Hiring[]}
          onChange={(v) => set({ hiring_types: v })}
        />
      </CardContent>
    </Card>
  )
}

/** Soglia della partita IVA: serve solo se la partita IVA è tra i modi di assunzione o i contratti accettati. */
export function VatThreshold({ prefs, set }: SectionProps) {
  const hiring = (prefs.hiring_types ?? []) as Hiring[]
  const contracts = prefs.contracts ?? []
  if (!hiring.includes("b2b") && !contracts.includes("Partita IVA")) return null
  return (
    <NumberField
      id="soglia-iva"
      label="Soglia della partita IVA (€ l'anno)"
      hint="es. 85000"
      min={0}
      value={prefs.vat_threshold}
      onChange={(v) => set({ vat_threshold: v })}
    />
  )
}

export function LevelSection({ prefs, set }: SectionProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Livello</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-1">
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
        <span className="text-xs text-muted-foreground">
          Vuoto: tutti i livelli. Un annuncio di un altro livello perde punti,
          non sparisce.
        </span>
      </CardContent>
    </Card>
  )
}
