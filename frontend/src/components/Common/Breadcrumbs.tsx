// Briciole di pane nella testata: «Annunci › Magazziniere carrellista». L'ultima voce è la pagina corrente.
import { Link } from "@tanstack/react-router"
import { ChevronRight } from "lucide-react"

import { useCurrentBreadcrumbs } from "@/lib/breadcrumbs"

export default function Breadcrumbs() {
  const items = useCurrentBreadcrumbs()
  if (items.length === 0) return null
  return (
    <nav
      aria-label="Percorso"
      data-testid="briciole"
      className="flex min-w-0 items-center gap-1.5 text-sm"
    >
      {items.map((c, i) => {
        const last = i === items.length - 1
        return (
          <span
            key={`${c.label}-${c.to ?? i}`}
            className="flex min-w-0 items-center gap-1.5"
          >
            {i > 0 && (
              <ChevronRight
                className="text-muted-foreground size-3.5 shrink-0"
                aria-hidden="true"
              />
            )}
            {c.to && !last ? (
              <Link
                to={c.to}
                className="text-foreground-secondary hover:text-foreground shrink-0 rounded-sm"
              >
                {c.label}
              </Link>
            ) : (
              <span
                aria-current={last ? "page" : undefined}
                title={c.label}
                className={last ? "truncate font-semibold" : "shrink-0"}
              >
                {c.label}
              </span>
            )}
          </span>
        )
      })}
    </nav>
  )
}
