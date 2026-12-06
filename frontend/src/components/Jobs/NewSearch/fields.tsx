// Pezzi della finestra «Nuova ricerca»: scelte a chip, elenchi con chip, gruppi che si aprono, numeri con unità.
import { ChevronDown, ChevronRight, Plus, X } from "lucide-react"
import {
  type ComponentProps,
  type ReactNode,
  useEffect,
  useId,
  useRef,
  useState,
} from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { cn } from "@/lib/utils"

const chipClass = (on: boolean) =>
  cn(
    "inline-flex h-8 items-center gap-1 rounded-full border px-3 text-[13px] transition-colors touch:h-10",
    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
    on
      ? "border-primary bg-primary/10 text-foreground"
      : "border-border-strong bg-card text-foreground-secondary hover:bg-surface-2",
  )

/** Una scelta tra poche: un clic sulla voce scelta la toglie (campo vuoto = come nelle Preferenze). */
export function ChoiceChips<T extends string | number>({
  label,
  options,
  value,
  onChange,
  format = String,
  defaultValue,
}: {
  label: string
  options: T[]
  value: T | undefined
  onChange: (v: T | undefined) => void
  format?: (v: T) => string
  /** Il valore che vale a campo vuoto (dalle Preferenze): evidenziato finché non se ne sceglie un altro. */
  defaultValue?: T
}) {
  return (
    <fieldset aria-label={label} className="flex flex-wrap gap-2">
      {options.map((o) => {
        const on = String(value ?? "").toLowerCase() === String(o).toLowerCase()
        const isDefault = value === undefined && o === defaultValue
        return (
          <button
            key={String(o)}
            type="button"
            aria-pressed={on}
            data-default={isDefault ? "true" : undefined}
            className={cn(
              chipClass(on),
              isDefault && "border-primary/60 border-dashed text-foreground",
            )}
            onClick={() => onChange(on ? undefined : o)}
          >
            {format(o)}
            {isDefault && (
              <span className="text-xs text-muted-foreground">
                · predefinito
              </span>
            )}
          </button>
        )
      })}
    </fieldset>
  )
}

/** Un elenco di voci scritte a mano (invio per aggiungere), con le proposte a un clic. */
export function TagField({
  label,
  placeholder,
  values,
  onChange,
  suggestions = [],
  suggestionsLabel,
}: {
  label: string
  placeholder: string
  values: string[]
  onChange: (v: string[]) => void
  suggestions?: string[]
  suggestionsLabel?: string
}) {
  const id = useId()
  const [text, setText] = useState("")
  const has = (v: string) =>
    values.some((x) => x.toLowerCase() === v.toLowerCase())
  const add = (raw: string) => {
    const v = raw.trim().replace(/\s+/g, " ")
    if (v && !has(v)) onChange([...values, v])
    setText("")
  }
  const free = suggestions.filter((s) => !has(s))
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="text-[13px] font-medium">
        {label}
      </label>
      {values.length > 0 && (
        <ul className="flex flex-wrap gap-2" aria-label={`${label}: scelte`}>
          {values.map((v) => (
            <li key={v} className={chipClass(true)}>
              {v}
              <button
                type="button"
                aria-label={`Togli ${v}`}
                className="-mr-1 grid size-5 place-items-center rounded-full hover:bg-surface-2"
                onClick={() => onChange(values.filter((x) => x !== v))}
              >
                <X className="size-3" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        <Input
          id={id}
          value={text}
          placeholder={placeholder}
          autoComplete="off"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault() // invio aggiunge la voce, non invia la finestra
              add(text)
            }
          }}
        />
        <Button
          type="button"
          variant="secondary"
          onClick={() => add(text)}
          disabled={!text.trim()}
        >
          Aggiungi
        </Button>
      </div>
      {free.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          {suggestionsLabel && (
            <span className="text-[13px] text-muted-foreground">
              {suggestionsLabel}
            </span>
          )}
          {free.map((s) => (
            <button
              key={s}
              type="button"
              className={chipClass(false)}
              onClick={() => add(s)}
            >
              <Plus className="size-3" aria-hidden="true" />
              {s}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

/** Colonna che scorre: con altro contenuto più in basso compare una fascia piena con la freccia (indizio di scorrimento). */
export function ScrollHint({
  className,
  children,
  label,
}: Pick<ComponentProps<"aside">, "className" | "children"> & {
  label: string
}) {
  const ref = useRef<HTMLElement>(null)
  const [more, setMore] = useState(false)
  // ad ogni disegno: il contenuto cambia (stima, chip) e con lui lo spazio che manca
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const check = () =>
      setMore(el.scrollHeight - el.scrollTop - el.clientHeight > 8)
    check()
    el.addEventListener("scroll", check, { passive: true })
    return () => el.removeEventListener("scroll", check)
  })
  return (
    <div className="relative flex min-h-0 flex-col">
      <aside ref={ref} className={className} aria-label={label}>
        {children}
      </aside>
      {more && (
        <div
          aria-hidden="true"
          data-testid="altro-sotto"
          className="pointer-events-none absolute inset-x-0 bottom-0 flex h-6 items-center justify-center gap-1 border-t bg-popover text-xs text-muted-foreground"
        >
          <ChevronDown className="size-3.5" />
          Scorri per altro
        </div>
      )}
    </div>
  )
}

export function NumberField({
  label,
  unit,
  value,
  onChange,
  placeholder,
  help,
  max,
}: {
  label: string
  unit: string
  value: number | undefined
  onChange: (v: number | undefined) => void
  placeholder?: string
  help?: ReactNode
  max?: number
}) {
  const id = useId()
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[13px] font-medium">
        {label}
      </label>
      <div className="flex items-center gap-2">
        <Input
          id={id}
          inputMode="numeric"
          className="w-32 text-right"
          value={value ?? ""}
          placeholder={placeholder}
          onChange={(e) => {
            const n = Number(e.target.value.replace(/\D/g, ""))
            onChange(n > 0 ? Math.min(n, max ?? n) : undefined)
          }}
        />
        <span className="text-[13px] text-muted-foreground">{unit}</span>
      </div>
      {help && <p className="text-xs text-muted-foreground">{help}</p>}
    </div>
  )
}

export function Field({
  label,
  help,
  children,
}: {
  label: string
  help?: ReactNode
  children: ReactNode
}) {
  return (
    <div className="flex flex-col gap-2">
      <span className="text-[13px] font-medium">{label}</span>
      {children}
      {help && <p className="text-xs text-muted-foreground">{help}</p>}
    </div>
  )
}

/** Gruppo che si apre: titolo, sintesi e quanti filtri ha dentro. */
export function Group({
  title,
  summary,
  count,
  open,
  onToggle,
  children,
}: {
  title: string
  summary: string
  count: number
  open: boolean
  onToggle: () => void
  children: ReactNode
}) {
  const id = useId()
  const Icon = open ? ChevronDown : ChevronRight
  return (
    <section className="rounded-[10px] border bg-card">
      <h3>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={id}
          onClick={onToggle}
          className="flex w-full items-center gap-3 px-4 py-3 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
        >
          <Icon className="size-4 shrink-0" aria-hidden="true" />
          <span className="text-sm font-semibold">{title}</span>
          <span className="min-w-0 flex-1 truncate text-[13px] font-normal text-muted-foreground">
            {summary}
          </span>
          {count > 0 ? (
            <span
              className="rounded-full bg-primary px-2 text-xs font-medium text-primary-foreground"
              role="img"
              aria-label={`${count} filtri attivi`}
            >
              {count}
            </span>
          ) : (
            <span className="text-xs font-normal text-muted-foreground">
              nessun filtro
            </span>
          )}
        </button>
      </h3>
      {open && (
        <div id={id} className="flex flex-col gap-4 border-t px-4 py-4">
          {children}
        </div>
      )}
    </section>
  )
}
