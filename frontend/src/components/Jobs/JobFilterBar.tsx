// Barra dei filtri degli Annunci, compatta (ridisegno R5): un campo «Cerca» e un menu «Filtri» con il resto; i filtri
// attivi diventano chip da togliere (una riga solo quando ce n'è almeno uno). Tutto resta nell'URL.
// Prima i campi stavano sempre aperti e l'elenco partiva a metà pagina (critico di R4).
import { SlidersHorizontal } from "lucide-react"
import { type ReactNode, useState } from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import { Switch } from "@/components/ui/switch"
import { activeFilters, type JobFilters } from "@/lib/jobFilters"
import { minScoreForVote, voteFromScore } from "@/lib/vote"
import {
  activeChips,
  CONTRACTS,
  draftFromFilters,
  filtersFromDraft,
  removeChip,
} from "./NewSearch/draft"

type Props = {
  filters: JobFilters
  sources: string[]
  onChange: (f: JobFilters) => void
  /** «Salva come ricerca»: apre la finestra con questi filtri. */
  onSave: () => void
}

const num = (v: string) => (Number(v) > 0 ? Number(v) : undefined)
const selectClass =
  "h-9 w-full rounded-md border border-border-strong bg-card px-2 text-sm"

function Field(p: { id: string; label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={p.id} className="text-xs text-muted-foreground">
        {p.label}
      </Label>
      {p.children}
    </div>
  )
}

/** Quanti filtri del menu sono accesi (il campo «Cerca» sta fuori e non conta). */
export const menuFilterCount = (f: JobFilters) =>
  Object.keys(activeFilters({ ...f, q: undefined })).length

/** Il campo «Cerca», sempre in vista. */
export function SearchField({
  filters,
  onChange,
}: Omit<Props, "sources" | "onSave">) {
  return (
    <Input
      id="filtro-testo"
      type="search"
      aria-label="Cerca negli annunci"
      className="h-8 w-56 text-sm"
      value={filters.q ?? ""}
      placeholder="Cerca: ruolo, azienda…"
      onChange={(e) =>
        onChange(activeFilters({ ...filters, q: e.target.value }))
      }
    />
  )
}

export function FilterMenu(p: Props) {
  const f = p.filters
  const [open, setOpen] = useState(false)
  const set = (patch: JobFilters) =>
    p.onChange(activeFilters({ ...f, ...patch }))
  const count = menuFilterCount(f)
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button variant="secondary" size="sm" aria-haspopup="dialog">
          <SlidersHorizontal className="size-4" aria-hidden="true" />
          Filtri
          {count > 0 && (
            <span
              className="rounded-full bg-primary px-1.5 text-xs font-medium text-primary-foreground"
              role="img"
              aria-label={`${count} attivi`}
            >
              {count}
            </span>
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent
        align="end"
        className="flex w-[360px] flex-col gap-3"
        aria-label="Filtri degli annunci"
      >
        <Field id="filtro-luogo" label="Luogo">
          <Input
            id="filtro-luogo"
            value={f.luogo ?? ""}
            onChange={(e) => set({ luogo: e.target.value })}
          />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field id="filtro-minuti" label="Tragitto max (min)">
            <Input
              id="filtro-minuti"
              type="number"
              min={0}
              value={f.minuti ?? ""}
              onChange={(e) => set({ minuti: num(e.target.value) })}
            />
          </Field>
          <Field id="filtro-ral" label="Stipendio min (€ l'anno)">
            <Input
              id="filtro-ral"
              type="number"
              min={0}
              step={1000}
              value={f.ral ?? ""}
              onChange={(e) => set({ ral: num(e.target.value) })}
            />
          </Field>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <Field id="filtro-voto" label="Voto minimo">
            <select
              id="filtro-voto"
              className={selectClass}
              value={f.punteggio ? voteFromScore(f.punteggio) : ""}
              onChange={(e) =>
                set({
                  punteggio: e.target.value
                    ? minScoreForVote(Number(e.target.value))
                    : undefined,
                })
              }
            >
              <option value="">Qualsiasi</option>
              {[10, 9, 8, 7, 6, 5, 4, 3, 2].map((v) => (
                <option key={v} value={v}>
                  {v} o più
                </option>
              ))}
            </select>
          </Field>
          <Field id="filtro-fonte" label="Fonte">
            <select
              id="filtro-fonte"
              className={selectClass}
              value={f.fonte ?? ""}
              onChange={(e) => set({ fonte: e.target.value || undefined })}
            >
              <option value="">Tutte</option>
              {p.sources.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <Field id="filtro-contratto" label="Contratto">
          <select
            id="filtro-contratto"
            className={selectClass}
            value={f.contratto?.toLowerCase() ?? ""}
            onChange={(e) => set({ contratto: e.target.value || undefined })}
          >
            <option value="">Tutti</option>
            {CONTRACTS.map((c) => (
              <option key={c} value={c.toLowerCase()}>
                {c}
              </option>
            ))}
          </select>
        </Field>
        <Field
          id="filtro-escludi"
          label="Escludi le parole (separate da virgola)"
        >
          <Input
            id="filtro-escludi"
            value={f.escludi ?? ""}
            onChange={(e) => set({ escludi: e.target.value })}
          />
        </Field>
        <div className="flex h-9 items-center gap-2">
          <Switch
            id="filtro-remoto"
            checked={Boolean(f.remoto)}
            onCheckedChange={(on) => set({ remoto: on || undefined })}
          />
          <Label htmlFor="filtro-remoto">Solo remoto</Label>
        </div>
        <div className="flex justify-between gap-2 border-t pt-3">
          <Button
            variant="ghost"
            size="sm"
            disabled={count === 0}
            className="disabled:opacity-100 disabled:text-muted-foreground"
            onClick={() =>
              p.onChange(activeFilters({ q: f.q, mansione: f.mansione }))
            }
          >
            Azzera
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              setOpen(false)
              p.onSave()
            }}
          >
            Salva ricerca
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  )
}

/** I filtri attivi come chip da togliere; nessuna riga se non ce n'è nessuno. */
export function ActiveFilterChips({
  filters,
  onChange,
}: {
  filters: JobFilters
  onChange: (f: JobFilters) => void
}) {
  const draft = draftFromFilters(filters)
  const chips = activeChips(draft, [], {})
  const extra = filters.mansione
    ? [{ label: `Mansione: ${filters.mansione}`, key: "mansione" as const }]
    : []
  if (chips.length + extra.length === 0) return null
  return (
    <ul
      aria-label="Filtri attivi"
      className="flex flex-wrap items-center gap-2"
      data-testid="filtri-attivi"
    >
      {chips.map((c) => (
        <li
          key={`${c.key}:${c.value}`}
          className="inline-flex h-7 items-center gap-1 rounded-full border border-primary bg-primary/10 pl-3 text-[13px]"
        >
          {c.label}
          <button
            type="button"
            aria-label={`Togli il filtro ${c.label}`}
            className="mr-1 grid size-5 place-items-center rounded-full hover:bg-surface-2"
            onClick={() =>
              onChange(
                activeFilters({
                  ...filtersFromDraft(removeChip(draft, c.key, c.value), []),
                  q: filters.q,
                  mansione: filters.mansione,
                }),
              )
            }
          >
            ×
          </button>
        </li>
      ))}
      {extra.map((c) => (
        <li
          key={c.key}
          className="inline-flex h-7 items-center gap-1 rounded-full border border-primary bg-primary/10 pl-3 text-[13px]"
        >
          {c.label}
          <button
            type="button"
            aria-label={`Togli il filtro ${c.label}`}
            className="mr-1 grid size-5 place-items-center rounded-full hover:bg-surface-2"
            onClick={() =>
              onChange(activeFilters({ ...filters, mansione: undefined }))
            }
          >
            ×
          </button>
        </li>
      ))}
      <li>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => onChange(activeFilters({ q: filters.q }))}
        >
          Togli tutti
        </Button>
      </li>
    </ul>
  )
}
