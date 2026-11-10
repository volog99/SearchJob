// Link dell'avviso di completezza: uno per pagina e mai verso la pagina in cui si è già, tranne quando
// apre un modulo (`/profilo?modifica=work`, spec 2026-11-10 §1).

export const COMPLETENESS_PAGES = {
  "/preferenze": "Completa le preferenze",
  "/profilo": "Completa il profilo",
} as const
export type CompletenessPage = keyof typeof COMPLETENESS_PAGES

export type CompletenessLink = {
  to: CompletenessPage
  search: { modifica?: string }
  label: string
}

export function completenessLinks(
  missing: { link?: string | null }[] | null | undefined,
  currentPath: string,
): CompletenessLink[] {
  const out = new Map<string, CompletenessLink>()
  for (const m of missing ?? []) {
    const [path, query = ""] = (m.link ?? "").split("?")
    if (!(path in COMPLETENESS_PAGES) || out.has(path)) continue
    const modifica = new URLSearchParams(query).get("modifica") ?? undefined
    if (path === currentPath && !modifica) continue
    const to = path as CompletenessPage
    out.set(path, {
      to,
      search: modifica ? { modifica } : {},
      label: COMPLETENESS_PAGES[to],
    })
  }
  return [...out.values()]
}
