// Test unitari (bun test) della Bacheca delle candidature (spec Bacheca §2, §5).
import { describe, expect, test } from "bun:test"

import {
  canDrop,
  columnOf,
  needsConfirm,
  statusFor,
} from "../../src/components/Applications/boardColumns"

describe("colonne della Bacheca", () => {
  test("ogni stato ha la sua colonna", () => {
    for (const s of [
      "preparazione",
      "in_compilazione",
      "pronta",
      "serve_intervento",
    ])
      expect(columnOf(s)).toBe("da_preparare")
    expect(columnOf("inviata")).toBe("inviata")
    expect(columnOf("risposta")).toBe("risposta")
    expect(columnOf("colloquio")).toBe("colloquio")
    expect(columnOf("offerta")).toBe("offerta")
    expect(columnOf("rifiutata")).toBe("chiusa")
    expect(columnOf("ritirata")).toBe("chiusa")
  })
  test("spostamenti permessi e conferme", () => {
    expect(canDrop("inviata", "da_preparare")).toBe(false)
    expect(canDrop("inviata", "inviata")).toBe(false)
    expect(canDrop("inviata", "colloquio")).toBe(true)
    expect(needsConfirm("offerta")).toBe(true)
    expect(needsConfirm("chiusa")).toBe(true)
    expect(needsConfirm("colloquio")).toBe(false)
    // una candidatura non ancora inviata non diventa «inviata» senza conferma (revisione Fase 8)
    expect(needsConfirm("inviata", "da_preparare")).toBe(true)
    expect(needsConfirm("colloquio", "inviata")).toBe(false)
    expect(statusFor("chiusa")).toBe("rifiutata")
    expect(statusFor("colloquio")).toBe("colloquio")
  })
})
