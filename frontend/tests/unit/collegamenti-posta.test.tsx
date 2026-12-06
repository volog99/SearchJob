// Riquadro «Posta per le candidature» (R9c): non collegata, collegata, nota fissa.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let Mail: typeof import("../../src/components/Settings/MailSection").default
let client: typeof import("../../src/client/client.gen").client
let baseBefore: string | undefined
let adapterBefore: unknown
let accounts: object[] = []

beforeAll(async () => {
  registerDom()
  client = (await import("../../src/client/client.gen")).client
  baseBefore = client.getConfig().baseURL
  client.setConfig({ baseURL: "http://localhost" })
  adapterBefore = client.getConfig().adapter
  client.setConfig({
    adapter: async (config: { url?: string }) => ({
      data: String(config.url).includes("/settings/mail") ? accounts : [],
      status: 200,
      statusText: "OK",
      headers: {},
      config,
    }),
  } as never)
  Mail = (await import("../../src/components/Settings/MailSection")).default
})
afterAll(() => {
  client.setConfig({ adapter: adapterBefore } as never)
  client.setConfig({ baseURL: baseBefore })
  unregisterDom()
})

describe("Posta per le candidature", () => {
  test("non collegata: lo dice, senza «Collegata» né pulsanti di verifica", async () => {
    accounts = []
    const m = await mountInRouter(<Mail />)
    await flush()
    const t = m.container.textContent ?? ""
    expect(t).toContain("Nessuna email collegata")
    expect(t).not.toContain("Collegata")
    expect(t).toContain("Anche senza posta collegata funziona")
    expect(m.container.querySelector("#collegamenti-email")).not.toBeNull()
    m.unmount()
  })

  test("collegata: indirizzo, badge, server di invio e di lettura", async () => {
    accounts = [
      {
        address: "marco@posta.esempio",
        smtp_host: "smtp.posta.esempio",
        smtp_port: 587,
        imap_host: "imap.posta.esempio",
      },
    ]
    const m = await mountInRouter(<Mail />)
    await flush()
    const t = m.container.textContent ?? ""
    expect(t).toContain("marco@posta.esempio")
    expect(t).toContain("Collegata")
    expect(t).toContain("invio da smtp.posta.esempio:587")
    expect(t).toContain("risposte lette da imap.posta.esempio")
    expect(t).not.toContain("Nessuna email collegata")
    m.unmount()
  })

  test("senza server IMAP dice che le risposte non si leggono", async () => {
    accounts = [
      { address: "a@b.esempio", smtp_host: "smtp.b.esempio", smtp_port: 465 },
    ]
    const m = await mountInRouter(<Mail />)
    await flush()
    expect(m.container.textContent).toContain("risposte non lette")
    m.unmount()
  })
})
