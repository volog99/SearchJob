// Filtri degli annunci (grafica 2026-11-10 §6): linguette segmentate con il conteggio in mono, esportazione a destra.
import { Download } from "lucide-react"
import type { ReactNode } from "react"

import type { JobWithMatch } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"

export const FILTER_NAMES = [
  "Tutti",
  "Sopra la soglia",
  "Nuovi",
  "Salvati",
  "Scartati",
] as const
export type Filter = (typeof FILTER_NAMES)[number]

export function filterPredicate(filter: Filter, threshold: number) {
  switch (filter) {
    case "Sopra la soglia":
      return (j: JobWithMatch) => (j.match?.score ?? 0) >= threshold
    case "Nuovi":
      return (j: JobWithMatch) => (j.match?.status ?? "nuovo") === "nuovo"
    case "Salvati":
      return (j: JobWithMatch) => j.match?.status === "salvato"
    default:
      return () => true // «Scartati» lo sceglie splitDiscarded
  }
}

export default function JobFilters({
  filter,
  counts,
  onChange,
  onExport,
  children,
}: {
  filter: Filter
  counts: Record<Filter, number>
  onChange: (f: Filter) => void
  onExport?: (fmt: "xlsx" | "csv") => void
  /** A destra, prima degli scaricamenti (scelta Elenco/Mappa). */
  children?: ReactNode
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <Tabs
        value={filter}
        onValueChange={(v) => onChange(v as Filter)}
        className="max-w-full overflow-x-auto"
      >
        <TabsList aria-label="Filtra gli annunci">
          {FILTER_NAMES.map((f) => (
            <TabsTrigger key={f} value={f} className="gap-1.5">
              {f}{" "}
              <Badge variant="count" className="text-[11px]">
                {counts[f]}
              </Badge>
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      {(onExport || children) && (
        <span className="flex flex-wrap items-center gap-2">
          {children}
          {onExport && (
            // un solo pulsante «Scarica» con le due scelte: libera spazio sulla riga delle linguette
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button size="sm" variant="ghost">
                  <Download className="size-4" aria-hidden="true" />
                  Scarica
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                {(["xlsx", "csv"] as const).map((fmt) => (
                  <DropdownMenuItem key={fmt} onSelect={() => onExport(fmt)}>
                    Scarica {fmt === "xlsx" ? "Excel" : "CSV"}
                  </DropdownMenuItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>
          )}
        </span>
      )}
    </div>
  )
}
