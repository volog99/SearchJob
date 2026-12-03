// Campi riusabili delle Preferenze: lista dal catalogo e gruppo di caselle.
import { useEffect, useState } from "react"
import type { Preferences } from "@/client"
import CatalogPicker from "@/components/Common/CatalogPicker"
import {
  type CatalogValue,
  fromLabels,
  toLabels,
} from "@/components/Common/catalogValue"
import { Label } from "@/components/ui/label"

export type ListKey =
  | "roles_wanted"
  | "roles_excluded"
  | "sectors_wanted"
  | "sectors_excluded"
  | "companies_excluded"
  | "agencies_excluded"

/** Valori di una lista delle preferenze come etichette del catalogo. */
export const listOf = (prefs: Preferences, k: ListKey) =>
  toLabels(fromLabels(prefs[k]))

export function ListField({
  id,
  label,
  hint,
  type,
  systemSearch,
  value,
  onChange,
}: {
  id: string
  label: string
  hint?: string
  type: string | null
  systemSearch?: boolean
  value: string[] | string
  onChange: (v: string[]) => void
}) {
  // valori locali: tengono il segno «personalizzato» finché la pagina è aperta
  const [vals, setVals] = useState<CatalogValue[]>(fromLabels(value))
  const saved = JSON.stringify(toLabels(fromLabels(value)))
  useEffect(() => {
    setVals((cur) =>
      JSON.stringify(toLabels(cur)) === saved
        ? cur
        : fromLabels(JSON.parse(saved) as string[]),
    )
  }, [saved])
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={id}>{label}</Label>
      <CatalogPicker
        id={id}
        type={type}
        multiple
        systemSearch={systemSearch}
        placeholder={type ? "Cerca o scrivi…" : "Scrivi un nome…"}
        value={vals}
        onChange={(v) => {
          setVals(v)
          onChange(toLabels(v))
        }}
      />
      {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
    </div>
  )
}

export function Checks({
  legend,
  options,
  value,
  onChange,
}: {
  legend: string
  options: string[]
  value: string[]
  onChange: (v: string[]) => void
}) {
  return (
    <fieldset className="flex flex-wrap gap-2">
      <legend className="mb-1 text-sm font-medium">{legend}</legend>
      {options.map((o) => (
        <label
          key={o}
          className="flex min-h-9 cursor-pointer items-center gap-2 rounded-[4px] border px-3 text-[13px] text-foreground-secondary transition-colors duration-150 has-[:checked]:border-primary has-[:checked]:bg-primary-soft has-[:checked]:text-foreground"
        >
          <input
            type="checkbox"
            checked={value.includes(o)}
            onChange={(e) =>
              onChange(
                e.target.checked ? [...value, o] : value.filter((x) => x !== o),
              )
            }
          />
          {o}
        </label>
      ))}
    </fieldset>
  )
}
