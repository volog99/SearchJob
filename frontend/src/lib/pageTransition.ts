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
