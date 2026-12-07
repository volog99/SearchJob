// «Scollega» la posta (R9c, parte 2): conferma sul posto, poi la rotta di cancellazione.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { act } from "react"

import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let Mail: typeof import("../../src/components/Settings/MailSection").default
let client: typeof import("../../src/client/client.gen").client
let baseBefore: string | undefined
let adapterBefore: unknown
let accounts: object[] = []
let deleted: string[] = []

beforeAll(async () => {
  registerDom()
  client = (await import("../../src/client/client.gen")).client
  baseBefore = client.getConfig().baseURL
  client.setConfig({ baseURL: "http://localhost" })
  adapterBefore = client.getConfig().adapter
  client.setConfig({
    adapter: async (config: { url?: string; method?: string }) => {
      if (config.method?.toLowerCase() === "delete") {
        deleted.push(String(config.url))
        accounts = []
      }
      return {
        data: String(config.url).includes("/settings/mail") ? accounts : [],
        status: 200,
        statusText: "OK",
        headers: {},
        config,
      }
    },
  } as never)
  Mail = (await import("../../src/components/Settings/MailSection")).default
})
afterAll(() => {
  client.setConfig({ adapter: adapterBefore } as never)
  client.setConfig({ baseURL: baseBefore })
  unregisterDom()
})

const button = (root: HTMLElement, label: string) =>
  [...root.querySelectorAll("button")].find((b) => b.textContent === label)

describe("Scollega la posta", () => {
  test("chiede conferma sul posto e non cancella finché non la dai", async () => {
    accounts = [
      { address: "marco@posta.esempio", smtp_host: "smtp.posta.esempio" },
    ]
    deleted = []
    const m = await mountInRouter(<Mail />)
    await flush()
    act(() => button(m.container, "Scollega")?.click())
    expect(m.container.textContent).toContain("Scollegare marco@posta.esempio?")
    expect(m.container.textContent).toContain("password")
    expect(deleted).toEqual([])
    act(() => button(m.container, "Annulla")?.click())
    expect(m.container.textContent).not.toContain("Scollegare marco")
    expect(deleted).toEqual([])
    m.unmount()
  })

  test("dopo la conferma l'account sparisce e tornano le istruzioni", async () => {
    accounts = [
      { address: "marco@posta.esempio", smtp_host: "smtp.posta.esempio" },
    ]
    deleted = []
    const m = await mountInRouter(<Mail />)
    await flush()
    act(() => button(m.container, "Scollega")?.click())
    act(() => button(m.container, "Sì, scollega")?.click())
    await flush()
    await flush()
    expect(deleted.length).toBe(1)
    expect(decodeURIComponent(deleted[0])).toContain("marco@posta.esempio")
    expect(m.container.textContent).toContain("Nessuna email collegata")
    m.unmount()
  })
})
