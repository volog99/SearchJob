// Quanto conta un criterio: quattro pulsanti «Non conta · Poco · Conta · Molto» con i punti sotto (spec ridisegno §3.3).
// I punti li calcola SearchJob (`jobs/levels.py`); qui si sceglie solo il livello. Adattato da `lvlc` del prototipo.
import { radioKeyHandler } from "@/components/Common/radioKeys"
import { cn } from "@/lib/utils"

export const LEVEL_NAMES = ["Non conta", "Poco", "Conta", "Molto"] as const

/** «+5» / «−10» / «0»; per il tetto, «max 50» o «—». */
export function levelCaption(
  points: number,
  sign: "+" | "−" | "tetto",
): string {
  if (sign === "tetto") return points >= 100 ? "—" : `max ${points}`
  return points === 0 ? "0" : `${sign}${points}`
}

export default function LevelPicker({
  label,
  points,
  value,
  onChange,
  sign = "+",
  disabled = false,
  className,
}: {
  label: string
  /** Punti dei quattro livelli, nell'ordine Non conta, Poco, Conta, Molto. */
  points: readonly [number, number, number, number]
  /** Livello scelto (0-3); vuoto o fuori scala: nessun pulsante scelto. */
  value: number | null | undefined
  onChange: (level: number) => void
  /** «+» a favore, «−» contro, «tetto» per il tetto al punteggio. */
  sign?: "+" | "−" | "tetto"
  disabled?: boolean
  className?: string
}) {
  const current =
    typeof value === "number" && value >= 0 && value <= 3 ? value : null
  return (
    <div
      role="radiogroup"
      aria-label={label}
      data-slot="level-picker"
      className={cn(
        "bg-background grid w-full grid-cols-4 gap-0.5 rounded-[9px] p-[3px] shadow-seg",
        className,
      )}
    >
      {LEVEL_NAMES.map((name, level) => {
        const checked = level === current
        const caption = levelCaption(points[level], sign)
        return (
          // biome-ignore lint/a11y/useSemanticElements: gruppo di pulsanti «radio» ARIA con frecce (come nel prototipo)
          <button
            key={name}
            type="button"
            role="radio"
            aria-checked={checked}
            aria-label={`${name}, ${
              sign === "tetto"
                ? points[level] >= 100
                  ? "nessun tetto"
                  : `punteggio al massimo ${points[level]}`
                : points[level] === 0
                  ? "nessun effetto"
                  : `${points[level]} punti`
            }`}
            tabIndex={checked || (current === null && level === 0) ? 0 : -1}
            disabled={disabled}
            onClick={() => onChange(level)}
            onKeyDown={radioKeyHandler(level, 4, onChange)}
            className={cn(
              "text-muted-foreground flex min-h-10 min-w-0 cursor-pointer flex-col items-center justify-center rounded-md px-1.5 py-1 text-[12px] leading-4 font-medium transition-colors",
              "hover:text-foreground disabled:cursor-not-allowed disabled:opacity-50",
              "focus-visible:ring-ring focus-visible:ring-2 focus-visible:outline-none",
              checked && "bg-surface-3 text-foreground shadow-seg-on",
            )}
          >
            {name}
            <span
              aria-hidden="true"
              className={cn(
                "font-mono text-[12px] tabular-nums",
                checked ? "text-foreground-secondary" : "text-muted-foreground",
              )}
            >
              {caption}
            </span>
          </button>
        )
      })}
    </div>
  )
}
