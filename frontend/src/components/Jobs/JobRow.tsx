// Riga compatta dell'annuncio (grafica 2026-11-10 §6, ridisegno R4): voto con quadrante e numero, titolo su una
// riga (due sotto lg), azienda · comune, stato a destra. Il clic apre il dettaglio accanto.
import { Bookmark, TriangleAlert } from "lucide-react"
import { memo } from "react"

import type { JobWithMatch } from "@/client"
import StatusBadge from "@/components/Common/StatusBadge"
import { Checkbox } from "@/components/ui/checkbox"
import VoteBadge from "@/components/Vote/VoteBadge"
import { cn } from "@/lib/utils"
import { voteFromScore, voteLabel } from "@/lib/vote"

export type Posting = {
  title?: string
  company?: string
  location?: string
  comune?: string
  apply_channel?: string
  apply_url?: string
}

/** L'etichetta con l'importo (netto o lordo), se l'AI l'ha stimato. */
export function moneyLabel(item: JobWithMatch): string | undefined {
  const found = item.match?.labels?.find((l) => String(l.text).includes("€"))
  return found ? String(found.text) : undefined
}

/** «80 − 30 per il tragitto»: il punteggio meno i minuti oltre i 15 (F9); vuoto senza tragitto o entro i 15. */
export function homeNote(item: JobWithMatch): string | undefined {
  const score = item.match?.score
  if (score == null || item.home_score == null || item.home_score === score)
    return undefined
  return `${score} − ${score - item.home_score} per il tragitto`
}

/** «jooble» → «Jooble», «email_alert» → «Email alert»: la fonte come si legge in elenco. */
export function sourceName(source?: string | null): string {
  const text = (source ?? "").replace(/_/g, " ").trim()
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : ""
}

/** Memoizzata con un gestore stabile: un clic ridisegna solo le due righe che cambiano (P6). */
export default memo(function JobRow({
  item,
  selected,
  applied,
  onSelect,
  compared,
  onCompare,
  homeOrder,
}: {
  item: JobWithMatch
  selected: boolean
  applied?: string
  onSelect: (id: string) => void
  /** Casella «Confronta» (spec otto funzioni §2.4): fino a 3 annunci. */
  compared?: boolean
  onCompare?: (id: string) => void
  /** Ordine «Migliori vicino a casa»: la riga dice come ci è arrivata. */
  homeOrder?: boolean
}) {
  const job = item.job.data as Posting
  const m = item.match
  const vote = m ? (item.vote ?? voteFromScore(m.score)) : null
  const scam = (m?.scam_flags ?? []).length > 0
  const money = moneyLabel(item)
  const title = job.title ?? "Annuncio"
  const note = homeOrder ? homeNote(item) : undefined
  const from = sourceName(item.job.source)
  const minutes = item.commute_minutes
  return (
    <li
      data-testid="riga-annuncio"
      data-job-id={item.job.id}
      // fuori schermo il browser rimanda il disegno: elenchi lunghi senza librerie (P6)
      className="flex items-center [content-visibility:auto] [contain-intrinsic-size:auto_56px]"
    >
      {onCompare && (
        <Checkbox
          className="ml-3"
          checked={Boolean(compared)}
          onCheckedChange={() => onCompare(item.job.id ?? "")}
          aria-label={`Confronta «${title}»`}
        />
      )}
      <button
        type="button"
        aria-pressed={selected}
        onClick={() => onSelect(item.job.id ?? "")}
        className={cn(
          "relative flex w-full items-center gap-3 px-3 py-2 text-left transition-colors duration-150 lg:min-h-14",
          "hover:bg-surface-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset",
          selected &&
            "bg-surface-2 before:absolute before:inset-y-0 before:left-0 before:w-[3px] before:bg-primary",
        )}
      >
        <span className="flex shrink-0 items-center lg:w-[6.5rem]">
          <VoteBadge vote={vote} className="w-10" />
          {vote != null && (
            <span
              data-testid="voto-etichetta"
              aria-hidden="true"
              className="text-xs text-muted-foreground max-lg:hidden"
            >
              {voteLabel(vote)}
            </span>
          )}
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <span
            title={title}
            className="text-sm font-semibold leading-5 max-lg:line-clamp-2 lg:truncate"
          >
            {title}
          </span>
          <span className="flex min-w-0 items-center gap-2 text-[13px] text-muted-foreground">
            <span className="truncate">
              {[
                job.company ?? "Azienda non indicata",
                job.comune ?? job.location,
              ]
                .filter(Boolean)
                .join(" · ")}
            </span>
            {from && (
              <span
                className="shrink-0 text-xs text-muted-foreground max-md:hidden"
                data-testid="fonte-riga"
              >
                {from}
              </span>
            )}
            {note && (
              <span
                className="shrink-0 font-mono text-xs tabular-nums"
                data-testid="nota-casa"
              >
                {note}
              </span>
            )}
            {/* sotto xl importo e stato vanno qui: il titolo tiene la sua larghezza (G2, G12) */}
            {money && (
              <span className="shrink-0 font-mono text-xs tabular-nums xl:hidden">
                {money.replace(/\s*\(stima\)$/, "")}
              </span>
            )}
            {applied && (
              <StatusBadge status={applied} className="shrink-0 xl:hidden" />
            )}
          </span>
        </span>
        <span className="flex shrink-0 items-center gap-2">
          {minutes != null && (
            <span
              className="font-mono text-xs text-foreground-secondary tabular-nums"
              data-testid="tragitto-riga"
            >
              {Math.round(minutes)} min
            </span>
          )}
          {money && (
            <span className="font-mono text-xs text-foreground-secondary tabular-nums max-xl:hidden">
              {money.replace(/\s*\(stima\)$/, "")}
            </span>
          )}
          {scam && (
            <TriangleAlert
              className="size-4 text-destructive"
              aria-label="Possibile truffa"
            />
          )}
          {applied && (
            <StatusBadge status={applied} className="max-xl:hidden" /> // G11
          )}
          {m?.status === "salvato" ? (
            <Bookmark
              className="size-4 fill-current text-primary"
              aria-label="Salvato"
            />
          ) : (
            <Bookmark
              className="size-4 text-muted-foreground/50"
              aria-hidden="true"
            />
          )}
        </span>
      </button>
    </li>
  )
})
