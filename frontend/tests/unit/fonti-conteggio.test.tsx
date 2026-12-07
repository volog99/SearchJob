// «Ultima lettura» con il numero di annunci per fonte (R9c, parte 2).
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import type { SourceOut } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let Table: typeof import("../../src/components/Sources/SourcesTable").default
let client: typeof import("../../src/client/client.gen").client
let adapterBefore: unknown
let baseBefore: string | undefined
let counts: Record<string, number> | "errore" = {}

beforeAll(async () => {
  registerDom()
  client = (await import("../../src/client/client.gen")).client
  baseBefore = client.getConfig().baseURL
  client.setConfig({ baseURL: "http://localhost" })
  adapterBefore = client.getConfig().adapter
  client.setConfig({
    adapter: async (config: { url?: string }) => {
      const isCounts = String(config.url).endsWith("/sources/counts")
      if (isCounts && counts === "errore")
        return Promise.reject(new Error("rete"))
      return {
        data: isCounts ? counts : [],
        status: 200,
        statusText: "OK",
        headers: {},
        config,
      }
    },
  } as never)
  Table = (await import("../../src/components/Sources/SourcesTable")).default
})
afterAll(() => {
  client.setConfig({ adapter: adapterBefore } as never)
  client.setConfig({ baseURL: baseBefore })
  unregisterDom()
})

const src = (over: Partial<SourceOut>) =>
  ({
    id: "s1",
    profile_id: "p",
    kind: "adzuna",
    name: "Adzuna",
    config: {},
    status: "attiva",
    last_error: null,
    last_run_at: "2026-12-06T10:30:00",
    created_at: "2026-12-01T10:00:00",
    key_missing: null,
    ...over,
  }) as SourceOut

describe("conteggio annunci per fonte", () => {
  test("accanto alla data c'è il numero, se la fonte ha annunci", async () => {
    counts = { s1: 12 }
    const m = await mountInRouter(<Table profileId="p" sources={[src({})]} />)
    await flush()
    await flush()
    expect(m.container.textContent).toContain("· 12")
    m.unmount()
  })

  test("letta ma senza annunci: «· 0»; con la rotta in errore resta la sola data", async () => {
    counts = {}
    const zero = await mountInRouter(
      <Table profileId="p" sources={[src({})]} />,
    )
    await flush()
    await flush()
    expect(zero.container.textContent).toContain("· 0")
    zero.unmount()
    counts = "errore"
    const m = await mountInRouter(<Table profileId="p" sources={[src({})]} />)
    await flush()
    await flush()
    expect(m.container.textContent).not.toContain("· ")
    m.unmount()
  })
})
