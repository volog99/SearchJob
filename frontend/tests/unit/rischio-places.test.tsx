// Google Places (decisione del 07/12/2026): il rischio sulla chiave sta scritto dove la chiave si mette e dove
// resta salvata, come per i portali dai termini severi.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { CatalogService, type KeyOut } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

const RISK =
  "Le condizioni di Google vietano di conservare le recensioni: rischio sulla tua chiave"

let AddKeyForm: typeof import("../../src/components/Settings/AddKeyForm").default
let KeyRow: typeof import("../../src/components/Settings/KeyRow").default
let TooltipProvider: typeof import("../../src/components/ui/tooltip").TooltipProvider
const original = CatalogService.readCatalog

beforeAll(async () => {
  registerDom()
  AddKeyForm = (await import("../../src/components/Settings/AddKeyForm"))
    .default
  KeyRow = (await import("../../src/components/Settings/KeyRow")).default
  TooltipProvider = (await import("../../src/components/ui/tooltip"))
    .TooltipProvider
  CatalogService.readCatalog = (() =>
    Promise.resolve({
      data: {
        items: ["google_places", "tavily"].map((id) => ({
          id,
          label: id,
          data: { tipo: "servizio", campi: [{ id: "api_key" }] },
        })),
      },
    })) as never
})
afterAll(() => {
  CatalogService.readCatalog = original
  unregisterDom()
})

const key = (service: string) =>
  ({
    id: "k",
    service,
    service_name: service,
    label: "Personale",
    kind: "servizio",
    balance: {},
    usage: { month: {}, total: {} },
  }) as unknown as KeyOut

async function shows(node: React.ReactNode) {
  const view = await mountInRouter(<TooltipProvider>{node}</TooltipProvider>)
  await flush()
  const found = (view.container.textContent ?? "").includes(RISK)
  view.unmount()
  return found
}

describe("Rischio sulla chiave di Google Places", () => {
  test("nel modulo che aggiunge la chiave, solo per Google Places", async () => {
    expect(await shows(<AddKeyForm initialService="google_places" />)).toBe(
      true,
    )
    expect(await shows(<AddKeyForm initialService="tavily" />)).toBe(false)
  })

  test("sulla chiave salvata, anche chiusa", async () => {
    expect(
      await shows(<KeyRow k={key("google_places")} canMoveFirst={false} />),
    ).toBe(true)
    expect(await shows(<KeyRow k={key("tavily")} canMoveFirst={false} />)).toBe(
      false,
    )
  })
})
