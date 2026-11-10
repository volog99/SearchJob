import { useNavigate } from "@tanstack/react-router"
import { Search } from "lucide-react"
import { useState } from "react"

import { Input } from "@/components/ui/input"
import {
  type FieldDef,
  fieldAnchor,
  searchFields,
  sectionOf,
} from "./settingsFields"

/** Cerca un'impostazione: apre la sezione e il riquadro, porta in vista il campo e lo evidenzia (§8.1). */
export default function SettingsSearch() {
  const navigate = useNavigate()
  const [query, setQuery] = useState("")
  const results = searchFields(query)
  const go = (field: FieldDef) => {
    setQuery("")
    navigate({
      to: "/settings/$section",
      params: { section: field.section },
      hash: fieldAnchor(field.key),
    })
  }
  return (
    <div className="relative w-full max-w-md">
      <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
      <Input
        type="search"
        aria-label="Cerca nelle impostazioni"
        placeholder="Cerca nelle impostazioni…"
        className="pl-8"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && results[0]) go(results[0])
          if (e.key === "Escape") setQuery("")
        }}
      />
      {query.trim() && (
        <ul
          aria-label="Risultati della ricerca"
          className="absolute z-20 mt-1 w-full overflow-hidden rounded-md border bg-popover shadow-md"
        >
          {results.length === 0 && (
            <li className="p-2 text-sm text-muted-foreground">
              Nessuna impostazione trovata.
            </li>
          )}
          {results.map((f) => (
            <li key={f.key}>
              <button
                type="button"
                className="flex w-full flex-col items-start p-2 text-left text-sm hover:bg-accent"
                onClick={() => go(f)}
              >
                <span className="font-medium">{f.label}</span>
                <span className="text-xs text-muted-foreground">
                  {sectionOf(f.section)?.title} › {f.group}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
