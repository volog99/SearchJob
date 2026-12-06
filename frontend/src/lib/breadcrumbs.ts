// «Dove sei» nella testata (spec ridisegno R2, prototipo `Annunci › titolo`): ogni pagina dice il suo percorso con
// `useBreadcrumbs`; la testata lo legge. Resta visibile anche quando il titolo della pagina esce dalla vista.
import { useEffect, useSyncExternalStore } from "react"

export type Crumb = { label: string; to?: string }

let current: Crumb[] = []
const listeners = new Set<() => void>()

function same(a: Crumb[], b: Crumb[]) {
  return (
    a.length === b.length &&
    a.every((c, i) => c.label === b[i].label && c.to === b[i].to)
  )
}

export function setBreadcrumbs(items: Crumb[]) {
  if (same(current, items)) return
  current = items
  for (const fn of listeners) fn()
}

const subscribe = (fn: () => void) => {
  listeners.add(fn)
  return () => {
    listeners.delete(fn)
  }
}

export const getBreadcrumbs = () => current

export function useCurrentBreadcrumbs(): Crumb[] {
  return useSyncExternalStore(
    subscribe,
    () => current,
    () => current,
  )
}

/** La pagina dichiara il suo percorso; all'uscita si toglie (una pagina senza percorso lascia la testata vuota). */
export function useBreadcrumbs(items: Crumb[]) {
  const key = JSON.stringify(items)
  useEffect(() => {
    setBreadcrumbs(JSON.parse(key) as Crumb[])
    return () => setBreadcrumbs([])
  }, [key])
}
