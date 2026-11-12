// Riga compatta dell'annuncio (grafica 2026-11-10 §6): 56 px, punteggio in un quadrato 36 px mono, titolo su una
// riga (due sotto lg), azienda · comune, stato a destra. Il clic apre il dettaglio accanto.
import { Star, TriangleAlert } from "lucide-react"
import { memo } from "react"

import type { JobWithMatch } from "@/client"
import StatusBadge from "@/components/Common/StatusBadge"
import { Checkbox } from "@/components/ui/checkbox"
import { cn } from "@/lib/utils"

export type Posting = {
  title?: string
  company?: string
  location?: string
  comune?: string
  apply_channel?: string
  apply_url?: string
}

export function scoreTone(score: number, threshold: number) {
  if (score >= threshold) return "border-success/60 text-success"
  if (score >= threshold - 20) return "border-border-strong text-foreground"
  return "border-border text-muted-foreground"
}

/** L'etichetta con l'importo (netto o lordo), se l'AI l'ha stimato. */
export function moneyLabel(item: JobWithMatch): string | undefined {
  const found = item.match?.labels?.find((l) => String(l.text).includes("€"))
  return found ? String(found.text) : undefined
}

/** Memoizzata con un gestore stabile: un clic ridisegna solo le due righe che cambiano (P6). */
export default memo(function JobRow({
  item,
  threshold,
  selected,
  applied,
  onSelect,
  compared,
  onCompare,
}: {
  item: JobWithMatch
  threshold: number
  selected: boolean
  applied?: string
  onSelect: (id: string) => void
  /** Casella «Confronta» (spec otto funzioni §2.4): fino a 3 annunci. */
  compared?: boolean
  onCompare?: (id: string) => void
}) {
  const job = item.job.data as Posting
  const m = item.match
  const score = m?.score ?? 0
  const scam = (m?.scam_flags ?? []).length > 0
  const money = moneyLabel(item)
  const title = job.title ?? "Annuncio"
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
        <span
          role="img"
          aria-label={`Affinità ${score} su 100`}
          className={cn(
            "flex size-9 shrink-0 items-center justify-center rounded-[6px] border font-mono text-sm font-semibold tabular-nums",
            scoreTone(score, threshold),
          )}
        >
          {m ? score : "–"}
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <span
            title={title}
            className="text-[15px] font-semibold leading-5 max-lg:line-clamp-2 lg:truncate"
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
          {m?.status === "salvato" && (
            <Star
              className="size-4 fill-current text-primary"
              aria-label="Salvato"
            />
          )}
        </span>
      </button>
    </li>
  )
})
