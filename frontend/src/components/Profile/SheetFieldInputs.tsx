// Campi di un modulo della scheda, dalla tabella di `sheetFields.ts` (spec 2026-11-10 §1).
// Nessun campo è obbligatorio; i valori già salvati in un formato diverso restano visibili.
import { useQuery } from "@tanstack/react-query"
import { Plus, X } from "lucide-react"
import { type Control, useFieldArray, useWatch } from "react-hook-form"

import CatalogPicker from "@/components/Common/CatalogPicker"
import { catalogQuery } from "@/components/Common/catalogQuery"
import { fromLabel } from "@/components/Common/catalogValue"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import {
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import {
  type FieldSpec,
  type FormValues,
  inputType,
  MAX_POINTS,
} from "./sheetFields"

type Props = { control: Control<FormValues>; spec: FieldSpec }

const AREA =
  "min-h-24 w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50"
const SELECT =
  "h-9 w-full rounded-md border border-input bg-background px-2 text-sm touch:h-11"

function Points({ control, spec }: Props) {
  const { fields, append, remove } = useFieldArray({
    control,
    name: spec.name as never,
  })
  const one = spec.name === "keywords" ? "parola chiave" : "punto"
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-1 text-sm font-medium">{spec.label}</legend>
      {fields.map((f, i) => (
        <div key={f.id} className="flex items-start gap-2">
          <FormField
            control={control}
            name={`${spec.name}.${i}.text`}
            render={({ field }) => (
              <FormItem className="flex-1">
                <FormControl>
                  <Input
                    aria-label={`${spec.label} ${i + 1}`}
                    {...field}
                    value={String(field.value ?? "")}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label={`Togli ${one} ${i + 1}`}
            onClick={() => remove(i)}
          >
            <X className="size-4" />
          </Button>
        </div>
      ))}
      {fields.length < MAX_POINTS && (
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="self-start"
          onClick={() => append({ text: "" } as never)}
        >
          <Plus className="size-4" /> Aggiungi {one}
        </Button>
      )}
    </fieldset>
  )
}

function Categories({ control, spec }: Props) {
  const described = useQuery({
    ...catalogQuery(spec.catalog ?? "", "", "", 100),
    enabled: Boolean(spec.catalog),
  })
  const info = new Map(
    (described.data?.items ?? []).map((i) => [i.id, i.description ?? ""]),
  )
  return (
    <FormField
      control={control}
      name={spec.name}
      render={({ field }) => {
        const value = (field.value as string[] | undefined) ?? []
        const options = [
          ...(spec.options ?? []),
          ...value.filter((v) => !spec.options?.includes(v)),
        ]
        const toggle = (o: string, on: boolean) =>
          field.onChange(on ? [...value, o] : value.filter((v) => v !== o))
        return (
          <FormItem>
            <fieldset>
              <legend className="mb-1 text-sm font-medium">{spec.label}</legend>
              <div className="flex flex-wrap gap-x-4 gap-y-2">
                {options.map((o) => (
                  <div
                    key={o}
                    className="flex items-center gap-1.5 text-sm touch:py-2"
                  >
                    <Checkbox
                      id={`${spec.name}-${o}`}
                      checked={value.includes(o)}
                      onCheckedChange={(c) => toggle(o, c === true)}
                    />
                    <label
                      htmlFor={`${spec.name}-${o}`}
                      title={info.get(o) || undefined}
                    >
                      {o}
                    </label>
                  </div>
                ))}
              </div>
            </fieldset>
          </FormItem>
        )
      }}
    />
  )
}

/** Un valore dal catalogo (es. le lingue), o scritto a mano se non c'è. */
function CatalogField({ control, spec }: Props) {
  return (
    <FormField
      control={control}
      name={spec.name}
      render={({ field }) => (
        <FormItem>
          <FormLabel>{spec.label}</FormLabel>
          <FormControl>
            <CatalogPicker
              type={spec.catalog ?? null}
              value={fromLabel(String(field.value ?? ""))}
              onChange={(values) => field.onChange(values[0]?.label ?? "")}
              allowCustom
              placeholder={`Cerca ${spec.label.toLowerCase()}…`}
            />
          </FormControl>
          <FormMessage />
        </FormItem>
      )}
    />
  )
}

function Toggle({ control, spec }: Props) {
  return (
    <FormField
      control={control}
      name={spec.name}
      render={({ field }) => (
        <FormItem className="flex items-center gap-2 touch:min-h-10">
          <FormControl>
            {spec.kind === "switch" ? (
              <Switch
                checked={Boolean(field.value)}
                onCheckedChange={field.onChange}
              />
            ) : (
              <Checkbox
                checked={Boolean(field.value)}
                onCheckedChange={(c) => field.onChange(c === true)}
              />
            )}
          </FormControl>
          <FormLabel className="font-normal touch:min-h-10 touch:flex-1">
            {spec.label}
          </FormLabel>
        </FormItem>
      )}
    />
  )
}

function Single({ control, spec, initial }: Props & { initial: FormValues }) {
  const current = useWatch({ control, name: "current" })
  const start = String(initial[spec.name] ?? "")
  return (
    <FormField
      control={control}
      name={spec.name}
      render={({ field }) => {
        const value = String(field.value ?? "")
        const options = spec.options ?? []
        return (
          <FormItem>
            <FormLabel>{spec.label}</FormLabel>
            <FormControl>
              {spec.kind === "textarea" ? (
                <textarea className={AREA} {...field} value={value} />
              ) : spec.kind === "select" ? (
                <select className={SELECT} {...field} value={value}>
                  <option value="">—</option>
                  {value && !options.includes(value) && (
                    <option value={value}>{value}</option>
                  )}
                  {options.map((o) => (
                    <option key={o} value={o}>
                      {o}
                    </option>
                  ))}
                </select>
              ) : (
                <Input
                  type={inputType(spec.kind, start)}
                  {...field}
                  value={value}
                  disabled={spec.name === "endDate" && Boolean(current)}
                />
              )}
            </FormControl>
            {spec.hint && <FormDescription>{spec.hint}</FormDescription>}
            <FormMessage />
          </FormItem>
        )
      }}
    />
  )
}

export default function SheetFieldInputs({
  control,
  fields,
  initial,
}: {
  control: Control<FormValues>
  fields: FieldSpec[]
  initial: FormValues
}) {
  return (
    <div className="flex flex-col gap-4">
      {fields.map((spec) =>
        spec.kind === "points" ? (
          <Points key={spec.name} control={control} spec={spec} />
        ) : spec.kind === "categories" ? (
          <Categories key={spec.name} control={control} spec={spec} />
        ) : spec.kind === "catalog" ? (
          <CatalogField key={spec.name} control={control} spec={spec} />
        ) : spec.kind === "switch" || spec.kind === "current" ? (
          <Toggle key={spec.name} control={control} spec={spec} />
        ) : (
          <Single
            key={spec.name}
            control={control}
            spec={spec}
            initial={initial}
          />
        ),
      )}
    </div>
  )
}
