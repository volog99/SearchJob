// «Quando una fonte non risponde» (R9c, parte 2): le due soglie sono campi veri di Fonti di ricerca.

import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"

import { registerDom, unregisterDom } from "./dom"

beforeAll(registerDom)
afterAll(unregisterDom)

describe("soglie delle fonti che non rispondono", () => {
  test("si trovano nelle impostazioni, nel gruppo giusto, e vuoto non rompe nulla", async () => {
    const { searchFields } = await import(
      "../../src/components/Settings/settingsFields"
    )
    const avvisa = searchFields("Avvisami dopo")[0]
    const spegni = searchFields("Spegni la fonte dopo")[0]
    expect(avvisa?.section).toBe("ricerca")
    expect(avvisa?.group).toBe("Quando una fonte non risponde")
    expect(spegni?.key).toBe("source_off_after")
    expect(spegni?.recommended).toBeNull()
  })

  test("la notifica ha la sua riga tra gli eventi", async () => {
    const src = readFileSync(
      "src/components/Settings/NotificationsSection.tsx",
      "utf8",
    )
    expect(src).toContain('"fonte_non_risponde", "Una fonte non risponde"')
  })
})
