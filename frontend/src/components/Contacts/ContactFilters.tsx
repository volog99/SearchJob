import { Input } from "@/components/ui/input"

export type ContactFilter =
  | "candidato"
  | "risposta"
  | "solo_annuncio"
  | "non_contattare"
  | "promemoria"

const FILTERS: [ContactFilter | undefined, string][] = [
  [undefined, "Tutti"],
  ["candidato", "Candidato"],
  ["risposta", "Mi ha risposto"],
  ["solo_annuncio", "Solo annuncio"],
  ["non_contattare", "Non contattare"],
  ["promemoria", "Con promemoria"],
]

/** Ricerca libera e filtri della rubrica (spec Contatti §7). */
export default function ContactFilters({
  q,
  filter,
  onQ,
  onFilter,
}: {
  q: string
  filter?: ContactFilter
  onQ: (q: string) => void
  onFilter: (f?: ContactFilter) => void
}) {
  return (
    <div className="flex flex-col gap-3">
      <Input
        value={q}
        onChange={(e) => onQ(e.target.value)}
        placeholder="Cerca nome, azienda, email…"
        aria-label="Cerca nei contatti"
        className="max-w-sm"
      />
      <fieldset
        className="flex flex-wrap gap-1 rounded-lg border p-1"
        aria-label="Filtri"
      >
        {FILTERS.map(([value, label]) => (
          <button
            key={label}
            type="button"
            aria-pressed={filter === value}
            onClick={() => onFilter(value)}
            className={`rounded-md px-3 py-1 text-sm touch:py-2.5 ${filter === value ? "bg-foreground text-background" : ""}`}
          >
            {label}
          </button>
        ))}
      </fieldset>
    </div>
  )
}
