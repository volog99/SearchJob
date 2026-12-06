// Le Preferenze arrivate in ritardo non cancellano ciò che l'utente ha già scritto nella ricerca delle fonti.
import { describe, expect, test } from "bun:test"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act } from "react"

import { ProfileDataService } from "../../src/client"
import FindSources from "../../src/components/Sources/FindSources"
import { mount } from "./dom"

const flush = () =>
  act(async () => {
    await new Promise((r) => setTimeout(r, 0))
  })
// Scrittura come da tastiera. happy-dom non ha l'evento «input» per React: onChange dei campi di testo passa dal
// ramo di riserva (focus e rilascio di un tasto), come in dati-grezzi.test.tsx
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

async function open(late: boolean) {
  const original = ProfileDataService.dataGetPreferences
  let release: () => void = () => {}
  const prefs = { data: { roles_wanted: ["Magazziniere"], zone: "Roma" } }
  ProfileDataService.dataGetPreferences = (() =>
    late
      ? new Promise((r) => {
          release = () => r(prefs)
        })
      : Promise.resolve(prefs)) as unknown as typeof original
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  const view = mount(
    <QueryClientProvider client={qc}>
      <FindSources profileId="p" />
    </QueryClientProvider>,
  )
  const roles = () =>
    view.container.querySelector("#fonti-mansioni") as HTMLInputElement
  const zone = () =>
    view.container.querySelector("#fonti-zona") as HTMLInputElement
  return {
    view,
    roles,
    zone,
    release: () => act(async () => release()),
    done: () => {
      ProfileDataService.dataGetPreferences = original
      view.unmount()
    },
  }
}

describe("ricerca fonti e Preferenze in ritardo", () => {
  test("senza scrivere nulla le Preferenze riempiono i campi", async () => {
    const t = await open(true)
    await t.release()
    await flush()
    expect(t.roles().value).toBe("Magazziniere")
    expect(t.zone().value).toBe("Roma")
    t.done()
  })

  test("ciò che l'utente ha scritto prima non viene cancellato", async () => {
    const t = await open(true)
    await type(t.roles(), "Carrellista")
    await type(t.zone(), "Brescia")
    await t.release()
    await flush()
    expect(t.roles().value).toBe("Carrellista")
    expect(t.zone().value).toBe("Brescia")
    t.done()
  })

  test("toccato un solo campo, l'altro prende comunque le Preferenze", async () => {
    const t = await open(true)
    await type(t.roles(), "Carrellista")
    await t.release()
    await flush()
    expect(t.roles().value).toBe("Carrellista")
    expect(t.zone().value).toBe("Roma")
    t.done()
  })
})
