// R10: «Riprova» non sovrascrive il valore a cui torna «Annulla»; «Blocca ora» mostra l'esito nella riga.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { registerDom, unregisterDom } from "./dom"

let general: typeof import("../../src/components/Settings/GeneralSection")
let vault: typeof import("../../src/components/Settings/VaultBox")

beforeAll(async () => {
  registerDom()
  general = await import("../../src/components/Settings/GeneralSection")
  vault = await import("../../src/components/Settings/VaultBox")
})
afterAll(unregisterDom)

describe("formato delle date: Annulla e Riprova", () => {
  test("una scelta nuova ricorda il valore di prima", () => {
    expect(general.previousAfterChange(null, "numerico", false)).toBe(
      "numerico",
    )
  })
  test("«Riprova» tiene il valore originale", () => {
    // scelta nuova (salvataggio fallito), poi Riprova: Annulla deve tornare al valore di prima della scelta
    const afterChoice = general.previousAfterChange(null, "numerico", false)
    expect(general.previousAfterChange(afterChoice, "iso", true)).toBe(
      "numerico",
    )
  })
})

describe("«Blocca ora» scrive l'esito nella riga", () => {
  test("ogni stato ha il suo testo, da fermo nulla", () => {
    expect(vault.lockNote("idle")).toBeNull()
    expect(vault.lockNote("pending")).toContain("blocca")
    expect(vault.lockNote("success")).toBe("Bloccata.")
    expect(vault.lockNote("error")).toContain("riprova")
  })
})
