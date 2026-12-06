// Riquadro «Connettori» (R9c): conteggio vero (da verificare non è «in errore») e voci della libreria.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let Connectors: typeof import("../../src/components/Settings/ConnectorsSection").default
let client: typeof import("../../src/client/client.gen").client
let baseBefore: string | undefined
let adapterBefore: unknown

const connector = (id: string, status: string) => ({
  id,
  name: `Connettore ${id}`,
  status,
  enabled: true,
  tools: [],
  last_error: null,
})

beforeAll(async () => {
  registerDom()
  client = (await import("../../src/client/client.gen")).client
  baseBefore = client.getConfig().baseURL
  adapterBefore = client.getConfig().adapter
  client.setConfig({
    baseURL: "http://localhost",
    adapter: async (config: { url?: string }) => {
      const url = String(config.url)
      const data = url.includes("/catalog/")
        ? { items: [], total: 42 }
        : url.includes("/connectors")
          ? [
              connector("a", "ok"),
              connector("b", "da_verificare"),
              connector("c", "errore"),
            ]
          : []
      return { data, status: 200, statusText: "OK", headers: {}, config }
    },
  } as never)
  Connectors = (await import("../../src/components/Settings/ConnectorsSection"))
    .default
})
afterAll(() => {
  client.setConfig({ adapter: adapterBefore, baseURL: baseBefore } as never)
  unregisterDom()
})

describe("Connettori", () => {
  test("riquadro con il conteggio vero e le voci disponibili in libreria", async () => {
    const m = await mountInRouter(<Connectors />)
    await flush()
    await flush()
    const box = m.container.querySelector("[data-slot=box]")
    expect(box?.textContent).toContain("Connettori")
    const t = m.container.textContent ?? ""
    expect(t).toContain("1 collegati · 1 da verificare · 1 in errore")
    expect(t).toContain("42 disponibili")
    m.unmount()
  })
})
