// Feed ICS in abbonamento (spec funzioni prima del collaudo §2.6): crea, l'indirizzo si vede una volta, avviso.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { act } from "react"

import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let Feed: typeof import("../../src/components/Settings/CalendarFeedCard").CalendarFeed
let client: typeof import("../../src/client/client.gen").client
let baseBefore: string | undefined
let adapterBefore: unknown
let active = false
let posts = 0
const PATH = "/api/v1/calendar/tok-finto/searchjob.ics"

beforeAll(async () => {
  registerDom()
  client = (await import("../../src/client/client.gen")).client
  baseBefore = client.getConfig().baseURL
  client.setConfig({ baseURL: "http://localhost" })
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
  test("spento: si crea e l'indirizzo completo si vede subito", async () => {
    active = false
    posts = 0
    const m = await mountInRouter(<Feed profileId="p1" />)
    await flush()
    expect(m.container.textContent).toContain("nuovo Outlook")
    expect(m.container.querySelector("input")).toBeNull()
    act(() => button(m.container, "Crea l'indirizzo")?.click())
    await flush()
    await flush()
    expect(posts).toBe(1)
    const input = m.container.querySelector("input") as HTMLInputElement
    expect(input.value).toBe(`${window.location.origin}${PATH}`)
    expect(input.readOnly).toBe(true)
    m.unmount()
  })

  test("acceso: l'indirizzo non si rilegge, si rigenera o si spegne", async () => {
    active = true
    const m = await mountInRouter(<Feed profileId="p1" />)
    await flush()
    expect(m.container.querySelector("input")).toBeNull()
    expect(button(m.container, "Rigenera l'indirizzo")).toBeDefined()
    expect(button(m.container, "Spegni")).toBeDefined()
    expect(button(m.container, "Scarica tutto in .ics")).toBeDefined()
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
