/** La voce si accende sulla sua pagina o su una delle pagine che la rappresentano (`also`). */
export const isActiveItem = (
  item: { path: string; also?: string[] },
  currentPath: string,
) => currentPath === item.path || (item.also ?? []).includes(currentPath)
