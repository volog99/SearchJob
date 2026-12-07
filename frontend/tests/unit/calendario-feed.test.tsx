// Feed ICS in abbonamento (spec funzioni prima del collaudo §2.6): crea, l'indirizzo si vede una volta, avviso.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { act } from "react"

import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let ConfirmProvider: typeof import("../../src/components/Common/ConfirmProvider").ConfirmProvider
let Feed: typeof import("../../src/components/Settings/CalendarFeedCard").CalendarFeed
let client: typeof import("../../src/client/client.gen").client
let baseBefore: string | undefined
let adapterBefore: unknown
let active = false
let posts = 0
const PATH = "/api/v1/calendar/tok-finto/searchjob.ics"
const API_BASE = "http://127.0.0.1:8000"

beforeAll(async () => {
  registerDom()
  client = (await import("../../src/client/client.gen")).client
  baseBefore = client.getConfig().baseURL
  client.setConfig({ baseURL: API_BASE }) // diverso dall'origine della pagina: l'indirizzo usa quello dell'API
  adapterBefore = client.getConfig().adapter
  client.setConfig({
    adapter: async (config: { url?: string; method?: string }) => {
      const method = config.method?.toLowerCase()
      if (method === "post") {
        posts += 1
        active = true
      }
      const data =
        method === "post"
          ? { active: true, path: PATH }
          : { active, path: null }
      return { data, status: 200, statusText: "OK", headers: {}, config }
    },
  } as never)
  ConfirmProvider = (
    await import("../../src/components/Common/ConfirmProvider")
  ).ConfirmProvider
  Feed = (await import("../../src/components/Settings/CalendarFeedCard"))
    .CalendarFeed
})
afterAll(() => {
  client.setConfig({ adapter: adapterBefore } as never)
  client.setConfig({ baseURL: baseBefore })
  unregisterDom()
})

const button = (root: HTMLElement, label: string) =>
  [...root.querySelectorAll("button")].find((b) => b.textContent === label)

describe("calendario in abbonamento", () => {
  test("spento: si crea e l'indirizzo completo (base dell'API) si vede subito", async () => {
    active = false
    posts = 0
    const m = await mountInRouter(<Feed profileId="p1" profileName="Lavoro" />)
    await flush()
    expect(m.container.textContent).toContain("Calendario del profilo «Lavoro»")
    const warning = m.container.querySelector('[data-variant="warning"]')
    expect(warning?.textContent).toContain("nuovo Outlook")
    expect(warning?.textContent).toContain("fotografia")
    expect(m.container.textContent).toContain("«Nuovo calendario» › «In rete»")
    expect(m.container.querySelector("input")).toBeNull()
    act(() => button(m.container, "Crea l'indirizzo")?.click())
    await flush()
    await flush()
    expect(posts).toBe(1)
    const input = m.container.querySelector("input") as HTMLInputElement
    expect(input.value).toBe(`${API_BASE}${PATH}`)
    expect(input.readOnly).toBe(true)
    m.unmount()
  })

  test("acceso: l'indirizzo non si rilegge; rigenera chiede di togliere il vecchio", async () => {
    active = true
    const m = await mountInRouter(
      <ConfirmProvider>
        <Feed profileId="p1" profileName="Lavoro" />
      </ConfirmProvider>,
    )
    await flush()
    expect(m.container.querySelector("input")).toBeNull()
    expect(button(m.container, "Spegni")).toBeDefined()
    expect(button(m.container, "Scarica tutto in .ics")).toBeDefined()
    act(() => button(m.container, "Rigenera l'indirizzo")?.click())
    await flush()
    expect(document.body.textContent).toContain(
      "Togli il vecchio calendario SearchJob da Outlook o Thunderbird",
    )
    m.unmount()
  })

  test("si trova con la ricerca delle impostazioni", async () => {
    const { searchFields } = await import(
      "../../src/components/Settings/settingsFields"
    )
    const found = searchFields("outlook")[0]
    expect(found?.section).toBe("candidature")
    expect(found?.group).toBe("Calendario")
  })
})
