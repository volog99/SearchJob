// Interruttori della tabella Fonti (R9c): «Salvato» solo dopo la risposta, «Annulla» rimette lo stato di prima.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"
import { Toaster } from "sonner"

import type { SourceOut } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let Table: typeof import("../../src/components/Sources/SourcesTable").default
let useSources: typeof import("../../src/components/Sources/SourcesTab").useSources
let client: typeof import("../../src/client/client.gen").client
let adapterBefore: unknown
let baseBefore: string | undefined

type Req = { method?: string; url?: string; data?: string }
let handle: (req: Req) => Promise<unknown>

beforeAll(async () => {
  registerDom()
  client = (await import("../../src/client/client.gen")).client
  baseBefore = client.getConfig().baseURL
  adapterBefore = client.getConfig().adapter
  client.setConfig({
    baseURL: "http://localhost",
    adapter: async (config: Req) => ({
      data: await handle(config),
      status: 200,
      statusText: "OK",
      headers: {},
      config,
    }),
  } as never)
  Table = (await import("../../src/components/Sources/SourcesTable")).default
  useSources = (await import("../../src/components/Sources/SourcesTab"))
    .useSources
})
afterAll(() => {
  client.setConfig({ adapter: adapterBefore, baseURL: baseBefore } as never)
  unregisterDom()
})

const broken = {
  id: "s1",
  profile_id: "p",
  kind: "jsonld",
  name: "Rotta",
  config: {},
  status: "da_aggiornare",
  last_error: "Il sito è cambiato",
  last_run_at: null,
  created_at: "2026-12-01T10:00:00",
  key_missing: null,
} as SourceOut

function Live() {
  const q = useSources("p")
  return q.data ? <Table profileId="p" sources={q.data} /> : null
}

const buttons = (label: string) =>
  [...document.querySelectorAll("button")].filter(
    (b) => b.textContent === label,
  )
const badge = () =>
  document.querySelector("[data-source-status]")?.textContent ?? ""

describe("interruttori delle fonti", () => {
  test("«Annulla» dopo «Spegni la fonte» rimette la fonte da reimparare", async () => {
    let server = { ...broken }
    const sent: string[] = []
    let release = () => {}
    handle = async (req) => {
      if (req.method?.toUpperCase() !== "PATCH") return [server]
      const body = JSON.parse(req.data ?? "{}") as { status: string }
      sent.push(body.status)
      if (body.status === "attiva")
        await new Promise<void>((r) => {
          release = r
        })
      server = body.status === "attiva" ? { ...broken } : { ...server, ...body }
      return server
    }
    const m = await mountInRouter(
      <>
        <Toaster />
        <Live />
      </>,
    )
    await flush()
    expect(badge()).toBe("Da reimparare")
    act(() => buttons("Spegni la fonte")[0]?.click())
    await flush()
    await flush()
    expect(badge()).toBe("Spenta")
    const undo = buttons("Annulla")[0]
    expect(undo).toBeDefined()
    act(() => undo?.click())
    await flush()
    expect(badge()).toBe("Da reimparare")
    release()
    await flush()
    await flush()
    expect(sent).toEqual(["disattiva", "attiva"])
    expect(badge()).toBe("Da reimparare")
    expect(buttons("Reimpara").length).toBe(1)
    m.unmount()
  })

  test("se il server rifiuta, niente «Salvato» e l'interruttore torna com'era", async () => {
    handle = async (req) => {
      if (req.method?.toUpperCase() === "PATCH")
        throw Object.assign(new Error("rifiutato"), {
          response: { status: 500, data: { detail: "Rifiutato" } },
        })
      return [{ ...broken, name: "Sana", status: "attiva", last_error: null }]
    }
    const m = await mountInRouter(
      <>
        <Toaster />
        <Live />
      </>,
    )
    await flush()
    const sw = document.querySelector("[role=switch]") as HTMLButtonElement
    act(() => sw.click())
    await flush()
    await flush()
    expect(document.body.textContent).toContain("Rifiutato")
    expect(document.body.textContent).not.toContain("Salvato: Sana")
    expect(sw.getAttribute("aria-checked")).toBe("true")
    m.unmount()
  })
})
