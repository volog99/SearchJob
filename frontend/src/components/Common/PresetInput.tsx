// Tendina con valori consigliati più «Altro…» per scrivere a mano (spec Fase 10 §10.4).
// Un valore salvato che non è tra le scelte apre già «Altro…».
import { useEffect, useState } from "react"

import { Input } from "@/components/ui/input"

export type Preset = { value: string; label: string }

const OTHER = "__altro__"

export default function PresetInput({
  id,
  value,
  onChange,
  presets,
  placeholder,
  inputMode,
  className,
}: {
  id: string
  value: string
  onChange: (value: string) => void
  presets: Preset[]
  placeholder?: string
  inputMode?: "numeric" | "decimal" | "text"
  className?: string
}) {
  const known = presets.some((p) => p.value === value)
  const [custom, setCustom] = useState(!known && value !== "")
  useEffect(() => {
    if (!presets.some((p) => p.value === value) && value !== "") setCustom(true)
  }, [value, presets])
  return (
    <div className={`flex flex-wrap gap-2 ${className ?? ""}`}>
      <select
        id={id}
        className="h-9 rounded-md border bg-background px-2 text-sm"
        value={custom ? OTHER : value}
        onChange={(e) => {
          if (e.target.value === OTHER) return setCustom(true)
          setCustom(false)
          onChange(e.target.value)
        }}
      >
        {presets.map((p) => (
          <option key={p.value} value={p.value}>
            {p.label}
          </option>
        ))}
        <option value={OTHER}>Altro…</option>
      </select>
      {custom && (
        <Input
          aria-label="Valore scritto a mano"
          className="w-40"
          inputMode={inputMode}
          placeholder={placeholder}
          value={value}
          autoFocus
          onChange={(e) => onChange(e.target.value)}
        />
      )}
    </div>
  )
}
