import { Link } from "@tanstack/react-router"

import useAuth from "@/hooks/useAuth"
import { useKeys } from "./KeysSection"
import { SECTIONS, type SectionId } from "./settingsFields"

/** Quante cose chiedono attenzione in una sezione: oggi le chiavi AI che l'ultima verifica ha rifiutato. */
function useAttention(): Partial<Record<SectionId, number>> {
  const admin = Boolean(useAuth().user?.is_superuser)
  const keys = useKeys(admin).data ?? []
  const bad = keys.filter((k) => k.kind === "ai" && k.ok === false).length
  return bad ? { ai: bad } : {}
}

/** Elenco delle sezioni: colonna a sinistra su desktop, pagina iniziale su telefono (§8.1, §8.5). */
export default function SectionMenu({
  className = "",
}: {
  className?: string
}) {
  const attention = useAttention()
  return (
    <nav aria-label="Sezioni delle impostazioni" className={className}>
      <ul className="flex flex-col gap-0.5 rounded-lg border bg-card p-2">
        {SECTIONS.map((s) => (
          <li key={s.id}>
            <Link
              to="/settings/$section"
              params={{ section: s.id }}
              className="flex items-center justify-between gap-2 rounded-md border-l-2 border-transparent px-3 py-2 text-sm text-foreground-secondary transition-colors duration-150 hover:bg-surface-2 hover:text-foreground"
              activeProps={{
                className:
                  "border-l-2 border-primary bg-primary-soft font-medium text-foreground",
                "aria-current": "page",
              }}
            >
              {s.title}
              {attention[s.id] ? (
                <span
                  role="img"
                  aria-label={`${attention[s.id]} da guardare`}
                  className="flex size-5 shrink-0 items-center justify-center rounded-full bg-destructive text-[11px] font-semibold text-background"
                >
                  {attention[s.id]}
                </span>
              ) : null}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
