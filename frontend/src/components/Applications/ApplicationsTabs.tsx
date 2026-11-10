// Schede della sezione Candidature (spec Fase 10 §10.2): Risultati e Offerte non sono più voci del menu.
import { Link, useRouterState } from "@tanstack/react-router"

const TABS = [
  { to: "/candidature", label: "Candidature" },
  { to: "/risultati", label: "Risultati" },
  { to: "/offerte", label: "Offerte" },
] as const

export default function ApplicationsTabs() {
  const path = useRouterState().location.pathname
  return (
    <nav aria-label="Sezione candidature" className="flex gap-1 border-b">
      {TABS.map((t) => (
        <Link
          key={t.to}
          to={t.to}
          aria-current={path === t.to ? "page" : undefined}
          className={`-mb-px border-b-2 px-4 py-2 text-sm font-medium ${
            path === t.to
              ? "border-primary text-foreground"
              : "border-transparent text-muted-foreground hover:text-foreground"
          }`}
        >
          {t.label}
        </Link>
      ))}
    </nav>
  )
}
