import { Link } from "@tanstack/react-router"

import { SECTIONS } from "./settingsFields"

/** Elenco delle sezioni: menu a sinistra su desktop, pagina iniziale su telefono (§8.1, §8.5). */
export default function SectionMenu({
  className = "",
}: {
  className?: string
}) {
  return (
    <nav aria-label="Sezioni delle impostazioni" className={className}>
      <ul className="flex flex-col gap-1">
        {SECTIONS.map((s) => (
          <li key={s.id}>
            <Link
              to="/settings/$section"
              params={{ section: s.id }}
              className={`block rounded-r-md border-l-2 border-transparent px-3 py-2 text-sm text-foreground-secondary transition-colors duration-150 hover:bg-surface-2 hover:text-foreground ${s.sub ? "ml-4" : ""}`}
              activeProps={{
                className:
                  "border-l-2 border-primary bg-primary-soft font-medium text-foreground",
                "aria-current": "page",
              }}
            >
              {s.title}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
