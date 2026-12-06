// Passaggio animato (View Transition) solo quando cambia la pagina. Mentre dura, il browser non consegna i clic:
// scegliere un annuncio o un filtro cambia solo i parametri dell'URL e non deve animare nulla.
// Si decide qui e non con `defaultViewTransition.types`, che TanStack chiama solo se il browser supporta i tipi.
import type { AnyRouter } from "@tanstack/react-router"

export function onlyPageTransitions(router: AnyRouter): void {
  const animate = router.startViewTransition
  router.startViewTransition = (update) => {
    const from = router.stores.resolvedLocation.get()?.pathname
    return from === router.latestLocation.pathname ? update() : animate(update)
  }
}

/** Titolo della pagina in primo piano: il primo `h1` del contenuto, altrimenti il contenitore stesso. */
export function pageTitleOf(root: ParentNode = document): HTMLElement | null {
  return (
    root.querySelector<HTMLElement>("#contenuto h1") ??
    root.querySelector<HTMLElement>("#contenuto")
  )
}

/** Il fuoco si sposta sul titolo solo se oggi non è su un campo o in una finestra: mai strappare chi sta scrivendo. */
export function shouldMoveFocus(active: Element | null): boolean {
  if (!active || active === document.body) return true
  return Boolean(
    active.closest("[data-sidebar], header, nav, [data-slot='status-bar']"),
  )
}

/** L'annuncio di pagina ha una chiave nuova a ogni cambio: lo stesso testo ripetuto viene letto di nuovo. */
export const nextAnnouncement = (
  prev: { text: string; n: number },
  text: string,
): { text: string; n: number } => ({ text, n: prev.n + 1 })

/** Vero se è cambiata la pagina, non solo i parametri dell'indirizzo. */
export const pageChanged = (from: string | undefined, to: string): boolean =>
  from !== undefined && from !== to
