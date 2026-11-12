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
        className="flex w-fit flex-wrap gap-0.5 rounded-lg bg-muted p-[3px] text-muted-foreground" // segmentato: pillola su superficie 3, come le linguette dei filtri (G23)
        aria-label="Filtri"
      >
        {FILTERS.map(([value, label]) => (
          <button
            key={label}
            type="button"
            aria-pressed={filter === value}
            onClick={() => onFilter(value)}
            className={`rounded-md px-3 py-1 text-sm font-medium transition-colors touch:py-2.5 ${filter === value ? "bg-surface-3 text-foreground" : "hover:text-foreground"}`}
          >
            {label}
          </button>
        ))}
      </fieldset>
    </div>
  )
}
