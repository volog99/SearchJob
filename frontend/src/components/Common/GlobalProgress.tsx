// Barra globale di avanzamento (spec 2026-11-10 §4): 2 px in primario sotto l'intestazione, accesa durante il
// cambio di pagina e le richieste (useIsFetching); 0 → 80 % in 600 ms, 100 % all'arrivo, poi sparisce.
import { type Query, useIsFetching } from "@tanstack/react-query"
import { useRouterState } from "@tanstack/react-router"
import { useEffect, useState } from "react"

import { cn } from "@/lib/utils"

const HIDE_AFTER_MS = 400

export function GlobalProgressBar({ active }: { active: boolean }) {
  // visible resta vero per 400 ms dopo la fine, così si vede il 100 %
  const [visible, setVisible] = useState(active)
  useEffect(() => {
    if (active) {
      setVisible(true)
      return
    }
    const t = setTimeout(() => setVisible(false), HIDE_AFTER_MS)
    return () => clearTimeout(t)
  }, [active])
  if (!visible) return null
  return (
    <div
      role="progressbar"
      aria-label="Caricamento"
      aria-valuemin={0}
      aria-valuemax={100}
      data-state={active ? "loading" : "done"}
      data-slot="global-progress"
      className="pointer-events-none absolute inset-x-0 bottom-0 h-0.5 overflow-hidden"
    >
      <div
        className={cn(
          "bg-primary h-full w-full origin-left",
          active
            ? "animate-global-bar"
            : "scale-x-100 opacity-0 transition-[opacity] duration-300",
        )}
      />
    </div>
  )
}

/** Solo i caricamenti che l'utente aspetta (nessun dato a schermo): le riletture di fondo non la accendono. */
export const isForegroundFetch = (q: Query) => q.state.data === undefined

/** Collegata al router e alle query: da montare dentro l'intestazione (position: relative). */
export default function GlobalProgress() {
  const fetching = useIsFetching({ predicate: isForegroundFetch }) > 0
  const navigating = useRouterState({ select: (s) => s.status === "pending" })
  return <GlobalProgressBar active={fetching || navigating} />
}
