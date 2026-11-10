// Segnaposto di caricamento (spec 2026-11-10 §3): compare dopo 150 ms, resta almeno 300 ms, luccichio lento.
import * as React from "react"

import { cn } from "@/lib/utils"

type SkeletonProps = React.ComponentProps<"div"> & {
  /** Ritardo prima di mostrarlo (ms); 0 = subito. */
  delay?: number
  /** Permanenza minima una volta mostrato (ms), per evitare lampeggi. */
  minVisible?: number
  /** Quando passa a `false` il segnaposto sparisce, rispettando `minVisible`. */
  loading?: boolean
}

function Skeleton({
  className,
  delay = 150,
  minVisible = 300,
  loading = true,
  ...props
}: SkeletonProps) {
  const [visible, setVisible] = React.useState(delay === 0)
  const shownAt = React.useRef<number | null>(delay === 0 ? 0 : null)

  React.useEffect(() => {
    if (loading) {
      if (visible) return
      const t = setTimeout(() => {
        shownAt.current = Date.now()
        setVisible(true)
      }, delay)
      return () => clearTimeout(t)
    }
    if (!visible) return
    const elapsed = shownAt.current === 0 ? minVisible : Date.now() - (shownAt.current ?? 0)
    const t = setTimeout(() => setVisible(false), Math.max(0, minVisible - elapsed))
    return () => clearTimeout(t)
  }, [loading, visible, delay, minVisible])

  if (!visible) return null
  return (
    <div
      data-slot="skeleton"
      aria-hidden="true"
      className={cn("animate-shimmer rounded-md", className)}
      {...props}
    />
  )
}

export { Skeleton }
