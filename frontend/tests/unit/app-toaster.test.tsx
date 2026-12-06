// Avvisi dell'app: nella finestra del monitor non compaiono, perché coprivano titolo, «Pausa» e filtri
// (prova reale del monitor, 05/12/2026, schermata 07); altrove restano.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
} from "@tanstack/react-router"

import AppToaster from "../../src/components/Common/AppToaster"
import { mount, registerDom, unregisterDom } from "./dom"
import { flush } from "./router"

const at = (path: string) =>
  createRouter({
    routeTree: createRootRoute(),
    history: createMemoryHistory({ initialEntries: [path] }),
  })

const toaster = () =>
  document.querySelector("section[aria-label^='Notifications']")

describe("AppToaster", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("nella finestra principale gli avvisi ci sono", async () => {
    const view = mount(<AppToaster router={at("/annunci")} />)
    await flush()
    expect(toaster()).not.toBeNull()
    view.unmount()
  })

  test("nella finestra del monitor no: lo stato del server lo dice la finestra", async () => {
    const view = mount(<AppToaster router={at("/monitor")} />)
    await flush()
    expect(toaster()).toBeNull()
    view.unmount()
  })

  test("nella finestra del collaudo no: gli errori stanno dove nascono", async () => {
    const view = mount(<AppToaster router={at("/collaudo")} />)
    await flush()
    expect(toaster()).toBeNull()
    view.unmount()
  })

  test("se la finestra lascia il monitor tornano", async () => {
    const router = at("/monitor")
    const view = mount(<AppToaster router={router} />)
    await flush()
    await router.navigate({ to: "/" })
    await flush()
    expect(toaster()).not.toBeNull()
    view.unmount()
  })
})
