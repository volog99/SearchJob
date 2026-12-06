// Cornice delle Impostazioni, «Chiedi prima di chiudere» e rimandi: solo ciò che funziona davvero.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import {
  askBeforeClose,
  confirmCloseHandler,
  setAskBeforeClose,
} from "../../src/lib/confirmClose"
import { registerDom, unregisterDom } from "./dom"

beforeAll(registerDom)
afterAll(unregisterDom)

describe("chiedi prima di chiudere", () => {
  test("spento di serie e la scelta resta in questo browser", () => {
    localStorage.clear()
    expect(askBeforeClose()).toBe(false)
    setAskBeforeClose(true)
    expect(askBeforeClose()).toBe(true)
    setAskBeforeClose(false)
    expect(localStorage.length).toBe(0)
  })

  test("la chiusura si ferma solo se acceso", () => {
    localStorage.clear()
    const off = { preventDefault: () => (off.stopped = true), stopped: false }
    confirmCloseHandler(off as unknown as BeforeUnloadEvent)
    expect(off.stopped).toBe(false)
    setAskBeforeClose(true)
    const on = { preventDefault: () => (on.stopped = true), stopped: false }
    confirmCloseHandler(on as unknown as BeforeUnloadEvent)
    expect(on.stopped).toBe(true)
    setAskBeforeClose(false)
  })
})

describe("campi nuovi", () => {
  test("ogni riga nuova si trova con la ricerca delle impostazioni", async () => {
    const { searchFields } = await import(
      "../../src/components/Settings/settingsFields"
    )
    expect(searchFields("prima di chiudere")[0]?.section).toBe("generale")
    expect(searchFields("profilo attivo")[0]?.section).toBe("generale")
    expect(searchFields("documenti d'identità")[0]?.section).toBe("sicurezza")
  })
})
