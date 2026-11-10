// Link dell'avviso di completezza: senza doppioni e mai verso la pagina in cui si è già.

export const COMPLETENESS_PAGES = {
  "/preferenze": "Completa le preferenze",
  "/profilo": "Completa il profilo",
} as const
export type CompletenessPage = keyof typeof COMPLETENESS_PAGES

export function completenessLinks(
  missing: { link?: string | null }[] | null | undefined,
  currentPath: string,
): CompletenessPage[] {
  const links = new Set((missing ?? []).map((m) => m.link ?? ""))
  return [...links].filter(
    (link): link is CompletenessPage =>
      link in COMPLETENESS_PAGES && link !== currentPath,
  )
}
