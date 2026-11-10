import CatalogPicker from "./CatalogPicker"
import { fromLabel } from "./catalogValue"

// Zona = un comune, scelto con la stessa ricerca ovunque (Preferenze e procedura guidata).
type Props = {
  id?: string
  value: string | null | undefined
  onChange: (zone: string | null) => void
}

export default function ZonePicker({ id, value, onChange }: Props) {
  return (
    <CatalogPicker
      id={id}
      type="comuni"
      systemSearch
      placeholder="Cerca un comune…"
      value={fromLabel(value)}
      onChange={(v) => onChange(v[0]?.label ?? null)}
    />
  )
}
