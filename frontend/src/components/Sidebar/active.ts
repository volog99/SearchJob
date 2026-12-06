/** La voce si accende sulla sua pagina, su una delle pagine che la rappresentano (`also`) o sotto una di esse
 * (`/candidatura/colloquio/<id>` accende «Candidature»). */
export const isActiveItem = (
  item: { path: string; also?: string[] },
  currentPath: string,
) =>
  currentPath === item.path ||
  (item.also ?? []).some(
    (p) => currentPath === p || currentPath.startsWith(`${p}/`),
  )
