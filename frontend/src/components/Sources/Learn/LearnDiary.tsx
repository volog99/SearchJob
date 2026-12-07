// Diario di lettura: una riga per evento (ora in mono + testo). Scorre in fondo solo se l'utente era già in fondo.
import { useLayoutEffect, useRef } from "react"

import type { LearnEventOut } from "@/client"

const time = (iso: string) => {
  const d = new Date(iso)
  return Number.isNaN(d.getTime())
    ? ""
    : d.toLocaleTimeString("it-IT", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      })
}

export default function LearnDiary({ events }: { events: LearnEventOut[] }) {
  const box = useRef<HTMLDivElement>(null)
  const atBottom = useRef(true)
  // biome-ignore lint/correctness/useExhaustiveDependencies: scorre solo quando arrivano righe nuove
  useLayoutEffect(() => {
    const el = box.current
    if (el && atBottom.current) el.scrollTop = el.scrollHeight
  }, [events.length])
  return (
    <section aria-label="Diario di lettura" className="flex flex-col gap-1">
      <h3 className="text-sm font-semibold">Diario di lettura</h3>
      <div
        ref={box}
        aria-live="polite"
        className="max-h-44 overflow-y-auto rounded-md border bg-surface-2 p-2"
        data-testid="diario-apprendimento"
        onScroll={(e) => {
          const el = e.currentTarget
          atBottom.current =
            el.scrollHeight - el.scrollTop - el.clientHeight < 24
        }}
      >
        {events.length === 0 ? (
          <p className="text-[13px] text-muted-foreground">
            Il diario si compila man mano.
          </p>
        ) : (
          <ol className="flex flex-col gap-1 text-[13px]">
            {events.map((e) => (
              <li key={e.n} className="flex gap-2">
                <span className="shrink-0 font-mono text-xs text-muted-foreground tabular-nums">
                  {time(e.at)}
                </span>
                <span>{e.text}</span>
              </li>
            ))}
          </ol>
        )}
      </div>
    </section>
  )
}
