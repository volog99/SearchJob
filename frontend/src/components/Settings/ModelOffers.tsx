// Modelli e servizi offerti da una chiave, con icone e leggenda (spec Verifica chiavi §4).
import {
  BookOpen,
  Eye,
  FileSearch,
  Globe,
  HardDrive,
  type LucideIcon,
  PenLine,
  Scale,
  Star,
  Wrench,
} from "lucide-react"

import { Badge } from "@/components/ui/badge"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"

export type Offer = {
  id: string
  label?: string
  ok?: boolean | null
  in_catalog?: boolean
  caps?: string[]
  cost?: string | null
  best_for?: string[]
  star?: string[]
  new?: boolean
  missing?: boolean
}

/** «Cosa sa fare»: chiavi come in `ai/keycheck._caps`. */
export const CAPS: Record<string, { icon: LucideIcon; text: string }> = {
  visione: { icon: Eye, text: "Legge immagini e PDF scansionati" },
  strumenti: {
    icon: Wrench,
    text: "Usa strumenti (serve all'Assistente con i connettori)",
  },
  "ricerca web": { icon: Globe, text: "Cerca sul web" },
  "contesto lungo": {
    icon: BookOpen,
    text: "Testi lunghi (oltre 100.000 token)",
  },
  locale: { icon: HardDrive, text: "Locale e gratuito" },
}

/** «Più portato per»: categorie del catalogo con qualità ≥ 8. */
export const TASKS: Record<string, { icon: LucideIcon; text: string }> = {
  ragionamento: { icon: Scale, text: "Valutare annunci" },
  scrittura: { icon: PenLine, text: "Scrivere lettere e CV" },
  estrazione: { icon: FileSearch, text: "Leggere annunci e documenti" },
}

function Icon({
  icon: I,
  text,
  star,
}: {
  icon: LucideIcon
  text: string
  star?: boolean
}) {
  const label = star ? `${text} (il migliore dell'elenco)` : text
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          role="img"
          aria-label={label}
          className="inline-flex items-center gap-0.5 text-muted-foreground"
        >
          <I className="size-4" aria-hidden />
          {star && (
            <Star
              className="size-3 fill-amber-500 text-amber-500"
              aria-hidden
            />
          )}
        </span>
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  )
}

export function ModelLegend() {
  const items = [...Object.values(CAPS), ...Object.values(TASKS)]
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
      <span className="font-medium">Leggenda:</span>
      {items.map(({ icon: I, text }) => (
        <span key={text} className="inline-flex items-center gap-1">
          <I className="size-3.5" aria-hidden />
          {text}
        </span>
      ))}
      <span className="inline-flex items-center gap-1">
        <Star className="size-3.5 fill-amber-500 text-amber-500" aria-hidden />
        Il migliore dell'elenco per quel compito
      </span>
      <span>€ · €€ · €€€ costo indicativo</span>
    </div>
  )
}

export function OfferList({
  offers,
  models,
}: {
  offers: Offer[]
  models?: boolean
}) {
  if (!offers.length)
    return (
      <p className="text-sm text-muted-foreground">
        Premi «Verifica di nuovo» per vedere cosa offre questa chiave.
      </p>
    )
  const withIcons = models && offers.some((o) => o.in_catalog !== undefined)
  return (
    <div className="flex flex-col gap-2">
      {withIcons && <ModelLegend />}
      <ul className="flex flex-col gap-1 text-sm">
        {offers.map((o) => (
          <li key={o.id} className="flex flex-wrap items-center gap-2">
            <span aria-hidden>
              {o.missing ? "–" : o.ok === false ? "✗" : o.ok ? "✓" : "?"}
            </span>
            <span className={o.missing ? "line-through" : ""}>
              {o.label ?? o.id}
            </span>
            {o.new && <Badge>nuovo</Badge>}
            {o.missing && <Badge variant="outline">non più disponibile</Badge>}
            {o.ok == null && !o.missing && (
              <span className="text-muted-foreground">da provare</span>
            )}
            {withIcons && o.in_catalog === false && (
              <span className="text-muted-foreground">
                caratteristiche non note
              </span>
            )}
            {(o.caps ?? []).map((c) =>
              CAPS[c] ? (
                <Icon key={c} icon={CAPS[c].icon} text={CAPS[c].text} />
              ) : (
                <Badge key={c} variant="outline" className="text-xs">
                  {c}
                </Badge>
              ),
            )}
            {(o.best_for ?? [])
              .filter((t) => TASKS[t])
              .map((t) => (
                <Icon
                  key={t}
                  icon={TASKS[t].icon}
                  text={TASKS[t].text}
                  star={o.star?.includes(t)}
                />
              ))}
            {o.cost && <span className="text-muted-foreground">{o.cost}</span>}
          </li>
        ))}
      </ul>
    </div>
  )
}

export function RoleRecommendation({
  rows,
}: {
  rows: { role?: string; model?: string | null }[]
}) {
  if (!rows.length) return null
  return (
    <div className="flex flex-col gap-1 text-sm">
      <span className="font-medium">
        Cosa userebbe SearchJob con questa chiave
      </span>
      <ul className="grid gap-x-6 gap-y-0.5 sm:grid-cols-2">
        {rows.map((r) => (
          <li key={r.role} className="flex justify-between gap-2">
            <span className="text-muted-foreground">{r.role}</span>
            <span>{r.model ?? "nessun modello adatto"}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
