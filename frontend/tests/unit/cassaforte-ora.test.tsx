// Cassaforte nelle Impostazioni (R10): «Aperta dalle HH:MM» e «Reimposta le chiavi» con conferma nella riga.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

type Mod = typeof import("../../src/components/Settings/VaultBox")
let mod: Mod

beforeAll(async () => {
  registerDom()
  mod = await import("../../src/components/Settings/VaultBox")
})
afterAll(unregisterDom)

describe("cassaforte nelle Impostazioni", () => {
  test("dice da che ora è aperta, nell'ora di Roma", () => {
    expect(
      mod.vaultSentence({
        initialized: true,
        unlocked: true,
        unlocked_at: "2026-12-03T08:12:00+00:00",
      }),
    ).toContain("Aperta dalle 09:12")
  })
  test("senza l'ora dice solo che è aperta; bloccata e non creata", () => {
    const s = mod.vaultSentence
    expect(s({ initialized: true, unlocked: true })).toContain("Aperta:")
    expect(s({ initialized: true, unlocked: false })).toBe("Bloccata.")
    expect(s({ initialized: false, unlocked: false })).toBe(
      "Non ancora creata.",
    )
  })
  test("«Reimposta le chiavi» chiede conferma nella riga e non agisce da solo", async () => {
    let calls = 0
    const Reset = mod.ResetKeys
    const m = await mountInRouter(<Reset onReset={() => calls++} />)
    const buttons = () => [...m.container.querySelectorAll("button")]
    buttons()[0].click()
    await flush()
    expect(calls).toBe(0)
    expect(m.container.textContent).toContain("Sì, reimposta")
    buttons()[1].click() // Annulla
    await flush()
    expect(calls).toBe(0)
    expect(buttons()[0].textContent).toBe("Reimposta le chiavi")
    buttons()[0].click()
    await flush()
    buttons()[0].click() // «Sì, reimposta»
    await flush()
    expect(calls).toBe(1)
    m.unmount()
  })
})
