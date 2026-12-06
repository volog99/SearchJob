// Elenco di passi con la cifra in un cerchio (guide «Come si attiva», posta in 2 passi).
import { Children, type ReactNode } from "react"

export default function Steps({ children }: { children: ReactNode }) {
  return (
    <ol className="grid gap-2 text-sm text-foreground-secondary">
      {Children.toArray(children).map((step, i) => (
        <li key={i} className="flex items-start gap-2">
          <span
            aria-hidden
            className="grid size-5 shrink-0 place-items-center rounded-full bg-surface-2 text-[11px] font-semibold text-foreground tabular-nums"
          >
            {i + 1}
          </span>
          <span className="min-w-0 flex-1">{step}</span>
        </li>
      ))}
    </ol>
  )
}
