import { type ReactNode, useEffect, useState } from "react"

import type { AppSettings } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { formatNumberInput, parseNumberInput, rangeError } from "./numberInput"
import {
  type FieldDef,
  fieldAnchor,
  fieldsOf,
  type SectionId,
} from "./settingsFields"

type Values = Record<string, unknown>
type Save = (body: Record<string, unknown>) => void

function Recommended({ field, value }: { field: FieldDef; value: unknown }) {
  if (field.recommended === undefined) return null
  const same = (value ?? null) === field.recommended
  if (same)
    return (
      <Badge variant="secondary" className="text-xs">
        consigliato
      </Badge>
    )
  const shown =
    field.recommended === null
      ? "vuoto"
      : typeof field.recommended === "boolean"
        ? field.recommended
          ? "acceso"
          : "spento"
        : (field.options?.find(([v]) => v === field.recommended)?.[1] ??
          String(field.recommended).replace(".", ","))
  return (
    <span className="text-xs text-muted-foreground">consigliato: {shown}</span>
  )
}

/** Un campo con la sua riga di spiegazione; si salva da solo (numeri alla perdita del fuoco). */
export function FieldRow({
  field,
  value,
  save,
  disabled,
}: {
  field: FieldDef
  value: unknown
  save: Save
  disabled: boolean
}) {
  const id = fieldAnchor(field.key)
  const [text, setText] = useState(formatNumberInput(value))
  const [error, setError] = useState<string | null>(null)
  // un valore salvato che non è tra quelli consigliati apre già «Altro…»
  const [custom, setCustom] = useState(false)
  useEffect(() => {
    if (
      field.presets &&
      value != null &&
      !field.presets.includes(Number(value))
    )
      setCustom(true)
  }, [field.presets, value])
  useEffect(() => setText(formatNumberInput(value)), [value])
  const head = (
    <div className="flex flex-wrap items-center gap-2">
      <Label htmlFor={id}>{field.label}</Label>
      <Recommended field={field} value={value} />
    </div>
  )
  return (
    <div data-field={field.key} className="flex flex-col gap-1 p-1">
      {field.kind === "switch" ? (
        <div className="flex items-center gap-3">
          <Switch
            id={id}
            checked={Boolean(value)}
            disabled={disabled}
            onCheckedChange={(on) => save({ [field.key]: on })}
          />
          {head}
        </div>
      ) : (
        head
      )}
      {field.kind === "number" && field.presets && !custom && (
        <select
          id={id}
          className="h-9 w-40 rounded-md border bg-background px-2 text-sm"
          value={String(value ?? "")}
          disabled={disabled}
          onChange={(e) => {
            if (e.target.value === "altro") return setCustom(true)
            save({ [field.key]: Number(e.target.value) })
          }}
        >
          {field.presets.map((p) => (
            <option key={p} value={String(p)}>
              {String(p).replace(".", ",")}
            </option>
          ))}
          <option value="altro">Altro…</option>
        </select>
      )}
      {field.kind === "number" && (!field.presets || custom) && (
        <Input
          id={id}
          className="w-40"
          inputMode="decimal"
          value={text}
          disabled={disabled}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${id}-errore` : undefined}
          onChange={(e) => setText(e.target.value)}
          onBlur={() => {
            const parsed = parseNumberInput(text)
            if ("error" in parsed) return setError(parsed.error) // niente salvataggio
            const outside = rangeError(parsed.value, field.min, field.max)
            if (outside) return setError(outside) // il server lo rifiuterebbe: lo diciamo qui
            setError(null)
            if (parsed.value === (value ?? null)) return
            save({ [field.key]: parsed.value })
          }}
        />
      )}
      {error && (
        <span id={`${id}-errore`} className="text-xs text-destructive">
          {error}
        </span>
      )}
      {field.kind === "select" && (
        <select
          id={id}
          className="w-80 max-w-full rounded-md border bg-background px-2 py-1 text-sm"
          value={String(value ?? field.recommended ?? "")}
          disabled={disabled}
          onChange={(e) => save({ [field.key]: e.target.value })}
        >
          {field.options?.map(([v, label]) => (
            <option key={v} value={v}>
              {label}
            </option>
          ))}
        </select>
      )}
      <span className="text-xs text-muted-foreground">{field.help}</span>
    </div>
  )
}

/** Una scheda della sezione: campi normali, poi i tecnici nel riquadro «Avanzate» chiuso. */
export function SettingsGroup({
  section,
  group,
  data,
  save,
  admin,
  children,
  after,
}: {
  section: SectionId
  group: string
  data?: AppSettings
  save?: Save
  admin: boolean
  children?: ReactNode
  after?: ReactNode
}) {
  const fields = fieldsOf(section, group)
  const values = (data ?? {}) as Values
  const plain = fields.filter((f) => f.kind !== "custom" && !f.advanced)
  const advanced = fields.filter((f) => f.kind !== "custom" && f.advanced)
  const custom = fields.filter((f) => f.kind === "custom")
  const row = (f: FieldDef) => (
    <FieldRow
      key={f.key}
      field={f}
      value={values[f.key]}
      save={save ?? (() => {})}
      disabled={!admin || !data}
    />
  )
  return (
    <Card data-group={group}>
      <CardHeader>
        <CardTitle className="text-base">{group}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {custom.map((f) => (
          <span key={f.key} id={fieldAnchor(f.key)} />
        ))}
        {children}
        {plain.map(row)}
        {after}
        {advanced.length > 0 && (
          <details className="rounded-md border p-2">
            <summary className="cursor-pointer text-sm font-medium">
              Avanzate
            </summary>
            <div className="mt-2 flex flex-col gap-3">{advanced.map(row)}</div>
          </details>
        )}
      </CardContent>
    </Card>
  )
}
