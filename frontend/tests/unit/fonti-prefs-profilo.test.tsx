// Cambiando profilo, la ricerca delle fonti riparte dalle Preferenze del nuovo profilo, non dal testo del precedente.
import { expect, test } from "bun:test"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act } from "react"

import { ProfileDataService } from "../../src/client"
import SourcesTab from "../../src/components/Sources/SourcesTab"
import { mount } from "./dom"

const flush = () =>
  act(async () => {
    await new Promise((r) => setTimeout(r, 10))
  })
// happy-dom: onChange dei campi di testo passa da focus e rilascio di un tasto (come in fonti-prefs-corsa)
const type = async (el: HTMLInputElement, value: string) => {
  await act(async () => {
    const set = Object.getOwnPropertyDescriptor(
      Object.getPrototypeOf(el),
      "value",
    )?.set
    el.focus()
    set?.call(el, value)
    el.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true }))
  })
}

test("al cambio di profilo il testo toccato non resta", async () => {
  const original = ProfileDataService.dataGetPreferences
  ProfileDataService.dataGetPreferences = ((o: {
    path: { profile_id: string }
  }) =>
    Promise.resolve({
      data:
        o.path.profile_id === "p1"
          ? { roles_wanted: ["Cuoco"], zone: "Roma" }
          : { roles_wanted: ["Autista"], zone: "Torino" },
    })) as unknown as typeof original
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  const tree = (id: string) => (
    <QueryClientProvider client={qc}>
      <SourcesTab profileId={id} />
    </QueryClientProvider>
  )
  try {
    const view = mount(tree("p1"))
    await flush()
    const roles = () =>
      view.container.querySelector("#fonti-mansioni") as HTMLInputElement
    expect(roles().value).toBe("Cuoco")
    await type(roles(), "Muratore")
    view.rerender(tree("p2"))
    await flush()
    expect(roles().value).toBe("Autista")
    view.unmount()
  } finally {
    ProfileDataService.dataGetPreferences = original
  }
})
