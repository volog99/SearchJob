// Adattato da shadcn/ui new-york-v4 registry/new-york-v4/ui/progress.tsx (MIT)
// Avanzamento (spec 2026-11-10 §3): barra 4 px lineare o indeterminata, con etichetta e percentuale in mono; anello 16/20 px.
import type * as React from "react"

import { cn } from "@/lib/utils"

type ProgressProps = Omit<React.ComponentProps<"div">, "children"> & {
  /** Percentuale 0–100; assente o `indeterminate` = barra che scorre. */
  value?: number | null
  indeterminate?: boolean
  label?: React.ReactNode
}

function Progress({
  className,
  value,
  indeterminate,
  label,
  ...props
}: ProgressProps) {
  const known = !indeterminate && typeof value === "number"
  const pct = known ? Math.max(0, Math.min(100, Math.round(value))) : undefined
  return (
    <div
      data-slot="progress"
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={pct}
      aria-label={typeof label === "string" ? label : undefined}
      className={cn("flex w-full flex-col gap-1.5", className)}
      {...props}
    >
      {label && (
        <div className="flex items-center justify-between gap-3 text-[13px]">
          <span className="text-foreground-secondary min-w-0 truncate">
            {label}
          </span>
          {known && (
            <span className="text-muted-foreground font-mono tabular-nums">
              {pct}%
            </span>
          )}
        </div>
      )}
      <div className="bg-surface-3 relative h-1 w-full overflow-hidden rounded-full">
        <div
          data-slot="progress-indicator"
          className={cn(
            "bg-primary h-full rounded-full",
            known
              ? "transition-[width] duration-300 ease-out"
              : "animate-indeterminate absolute inset-y-0 left-0 w-1/3",
          )}
          style={known ? { width: `${pct}%` } : undefined}
        />
      </div>
    </div>
  )
}

/** Anello di avanzamento: con `value` disegna l'arco, senza gira. */
function Ring({
  value,
  size = 16,
  className,
  ...props
}: Omit<React.ComponentProps<"svg">, "width" | "height"> & {
  value?: number
  size?: 16 | 20
}) {
  const stroke = 2
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  const known = typeof value === "number"
  const pct = known ? Math.max(0, Math.min(100, value)) : 25
  return (
    <svg
      data-slot="ring"
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={known ? Math.round(pct) : undefined}
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      className={cn("shrink-0 -rotate-90", !known && "animate-spin", className)}
      {...props}
    >
      <circle
        cx={size / 2}
        cy={size / 2}
        r={r}
        fill="none"
        stroke="currentColor"
        strokeOpacity={0.2}
        strokeWidth={stroke}
      />
      <circle
        cx={size / 2}
        cy={size / 2}
        r={r}
        fill="none"
        stroke="var(--primary)"
        strokeWidth={stroke}
        strokeLinecap="round"
        strokeDasharray={c}
        strokeDashoffset={c * (1 - pct / 100)}
        className={known ? "transition-[stroke-dashoffset] duration-300" : undefined}
      />
    </svg>
  )
}

export { Progress, Ring }
