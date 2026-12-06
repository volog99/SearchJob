// Scelta del voto minimo per gli avvisi: dieci pulsanti con quadrante, numero e parola (spec ridisegno §3.2).
// Un solo componente per Preferenze e Impostazioni › Valutazione (stesso valore). `onChange` scatta a ogni clic o freccia: se il chiamante salva subito deve fare il debounce. Adattato da `vPick` del prototipo.
import { radioKeyHandler } from "@/components/Common/radioKeys"
import Quadrant from "@/components/Vote/Quadrant"
import { cn } from "@/lib/utils"
import { VOTE_LABELS } from "@/lib/vote"

export default function VoteThresholdPicker({
  value,
  onChange,
  disabled = false,
  label = "Voto minimo per gli avvisi",
  className,
}: {
  /** Voto scelto (1-10); vuoto o fuori scala: nessun pulsante scelto e il primo prende il Tab. */
  value: number | null | undefined
  onChange: (vote: number) => void
  disabled?: boolean
  label?: string
  className?: string
}) {
  const current = value && value >= 1 && value <= 10 ? Math.round(value) : null
  return (
    <div
      role="radiogroup"
      aria-label={label}
      data-slot="vote-threshold-picker"
      className={cn("grid grid-cols-10 gap-1.5", className)}
    >
      {VOTE_LABELS.map((word, i) => {
        const vote = i + 1
        const checked = vote === current
        return (
          // biome-ignore lint/a11y/useSemanticElements: gruppo di pulsanti «radio» ARIA con frecce (come nel prototipo)
          <button
            key={word}
            type="button"
            role="radio"
            aria-checked={checked}
            aria-label={`Voto ${vote}, ${word}`}
            tabIndex={checked || (current === null && vote === 1) ? 0 : -1}
            disabled={disabled}
            title={word}
            onClick={() => onChange(vote)}
            onKeyDown={radioKeyHandler(i, 10, (k) => onChange(k + 1))}
            className={cn(
              "text-foreground-secondary bg-background grid min-w-0 cursor-pointer justify-items-center gap-0.5 rounded-lg border px-0.5 py-2 text-[12px] leading-4 transition-colors",
              "border-[var(--line2)] hover:border-[var(--field)] disabled:cursor-not-allowed disabled:opacity-50",
              "focus-visible:ring-ring focus-visible:ring-2 focus-visible:outline-none",
              checked &&
                "bg-surface-2 text-foreground border-[var(--sel)] shadow-pick",
            )}
          >
            <Quadrant vote={vote} size={28} decorative />
            <b className="text-[14px] leading-[18px] font-semibold tabular-nums">
              {vote}
            </b>
            <span className="text-muted-foreground text-center break-words">
              {word}
            </span>
          </button>
        )
      })}
    </div>
  )
}
