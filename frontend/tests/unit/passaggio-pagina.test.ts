// Il passaggio animato vale solo tra pagine diverse: durante una View Transition il browser non consegna i clic,
// e scegliere un annuncio (che cambia solo i parametri dell'URL) perdeva il clic successivo (mappa.spec.ts).
// Router vero e browser senza i «tipi» delle View Transition: lì TanStack non chiama `types`.

import { afterAll, expect, test } from "bun:test"
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
} from "@tanstack/react-router"

import { onlyPageTransitions } from "../../src/lib/pageTransition"
import { registerDom, unregisterDom } from "./dom"

afterAll(unregisterDom)

test("cambio di pagina animato, cambio dei soli parametri no, anche senza i tipi", async () => {
  registerDom()
  let animated = 0
  Object.assign(document, {
    startViewTransition: (update: () => Promise<void>) => {
      animated++
      return { updateCallbackDone: update() }
    },
  })
  const root = createRootRoute()
  const page = (path: string) =>
    createRoute({ getParentRoute: () => root, path })
  const router = createRouter({
    routeTree: root.addChildren([page("/annunci"), page("/aziende")]),
    history: createMemoryHistory({ initialEntries: ["/annunci"] }),
    defaultViewTransition: true,
  })
  onlyPageTransitions(router)
  await router.load()
  const go = async (to: string, search: Record<string, string> = {}) => {
    const before = animated
    await router.navigate({ to, search } as never)
    return animated - before
  }
  expect(await go("/annunci", { annuncio: "a" })).toBe(0)
  expect(await go("/aziende")).toBe(1)
  expect(await go("/aziende", { q: "x" })).toBe(0)
  expect(router.state.location.search).toEqual({ q: "x" } as never)
})
