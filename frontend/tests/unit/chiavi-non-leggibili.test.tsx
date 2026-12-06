// Messaggio «chiavi non leggibili» (R9): frase chiara, conferma in due passi, il pulsante reimposta.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let View: typeof import("../../src/components/Settings/KeysUnreadable").KeysUnreadableView

beforeAll(async () => {
  registerDom()
  View = (await import("../../src/components/Settings/KeysUnreadable"))
    .KeysUnreadableView
})
afterAll(unregisterDom)

describe("KeysUnreadable", () => {
  test("dice cosa è successo e reimposta solo dopo la conferma", async () => {
    let calls = 0
    const onReset = () => {
      calls += 1
    }
    const m = await mountInRouter(<View onReset={onReset} />)
    const box = m.container.querySelector("[data-testid=chiavi-non-leggibili]")
    expect(box?.textContent).toContain("non si leggono da questo account")
    const buttons = () => [...(box?.querySelectorAll("button") ?? [])]
    buttons()[0].click() // «Reimposta le chiavi»: chiede conferma
    await flush()
    expect(calls).toBe(0)
    expect(box?.textContent).toContain("Sì, reimposta")
    buttons()[0].click()
    await flush()
    expect(calls).toBe(1)
    m.unmount()
  })
})
