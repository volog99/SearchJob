// Numero che sale (spec 2026-11-10 §3): 600 ms con rallentamento finale; con «riduci movimento» mostra subito il valore.
import * as React from "react"

/** Intero con il punto delle migliaia (1.234), senza dipendere dai dati di locale del runtime. */
export function formatCount(n: number): string {
  const whole = Math.abs(Math.round(n)).toString()
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ".")
  return n < 0 ? `-${grouped}` : grouped
}

/** Rallentamento cubico: parte veloce e si ferma dolcemente. */
export function easeOut(t: number): number {
  return 1 - (1 - t) ** 3
}

export function prefersReducedMotion(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  )
}

export function useCountUp(value: number, duration = 600): number {
  const reduced = prefersReducedMotion()
  const [shown, setShown] = React.useState(reduced ? value : 0)
  const fromRef = React.useRef(0)
  React.useEffect(() => {
    if (prefersReducedMotion() || duration <= 0) {
      setShown(value)
      return
    }
    const from = fromRef.current
    const start = performance.now()
    let frame = 0
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / duration)
      const next = from + (value - from) * easeOut(t)
      setShown(next)
      if (t < 1) frame = requestAnimationFrame(tick)
      else fromRef.current = value
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [value, duration])
  return shown
}

export default function CountUp({
  value,
  duration = 600,
  format = formatCount,
  className,
}: {
  value: number
  duration?: number
  format?: (n: number) => string
  className?: string
}) {
  const shown = useCountUp(value, duration)
  return (
    <span className={["tabular-nums", className].filter(Boolean).join(" ")}>
      {format(Math.round(shown))}
    </span>
  )
}
