// Monta un componente dentro un router in memoria e un QueryClient: serve a chi usa `Link` o useQuery.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router"
import { act, type ReactNode, useSyncExternalStore } from "react"

import { mount } from "./dom"

// Il timer vero, preso qui: un test con fakeClock() non deve bloccare il router.
const realSetTimeout = globalThis.setTimeout

export const flush = () =>
  act(async () => {
    await new Promise((r) => realSetTimeout(r, 0))
  })

// Un solo «nodo corrente» per modulo: i test sono in sequenza e ogni mount lo reimposta.
let current: ReactNode = null
const listeners = new Set<() => void>()
const subscribe = (cb: () => void) => {
  listeners.add(cb)
  return () => listeners.delete(cb)
}

function Current() {
  return useSyncExternalStore(subscribe, () => current)
}

export async function mountInRouter(node: ReactNode) {
  current = node
  const root = createRootRoute({ component: Current })
  const router = createRouter({
    routeTree: root,
    history: createMemoryHistory({ initialEntries: ["/"] }),
  })
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  const m = mount(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  await flush()
  return {
    ...m,
    rerender: async (next: ReactNode) => {
      current = next
      act(() => {
        for (const l of listeners) l()
      })
      await flush()
    },
  }
}
