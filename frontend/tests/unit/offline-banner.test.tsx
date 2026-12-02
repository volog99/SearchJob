// Striscia «senza connessione» (piano M3 T3.3): conto alla rovescia, «Riprova ora», ritorno con avviso.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"
import { toast } from "sonner"

import OfflineBanner from "../../src/components/Common/OfflineBanner"
import {
  configureOnline,
  reportNetworkError,
  resetOnline,
} from "../../src/hooks/useOnline"
import { fakeClock, mount, registerDom, unregisterDom } from "./dom"

describe("OfflineBanner", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("errore di rete → striscia con conto alla rovescia, poi ritorno", async () => {
    const clock = fakeClock()
    let checks = 0
    configureOnline({ check: async () => ++checks >= 2 })
    try {
      const view = mount(<OfflineBanner />)
      const text = () => view.container.textContent ?? ""
      expect(text()).toBe("")

      act(() => reportNetworkError())
      expect(text()).toContain("Senza connessione al server. Riprovo tra 5 s…")
      expect(view.container.querySelector('[role="alert"]')).not.toBeNull()
      clock.advance(1000)
      expect(text()).toContain("Riprovo tra 4 s")

      // «Riprova ora» chiama subito il controllo (che fallisce) e il conto riparte
      const retry = Array.from(view.container.querySelectorAll("button")).find(
        (b) => b.textContent === "Riprova ora",
      )
      expect(retry).toBeDefined()
      await act(async () => {
        retry?.click()
      })
      expect(checks).toBe(1)
      expect(text()).toContain("Riprovo tra 5 s")

      // allo scadere il secondo controllo riesce: striscia via e avviso
      clock.advance(5000)
      await act(async () => {})
      expect(checks).toBe(2)
      expect(text()).toBe("")
      const last = toast.getHistory().at(-1) as { title?: unknown } | undefined
      expect(String(last?.title)).toBe("Connessione ripristinata")
      view.unmount()
    } finally {
      clock.restore()
      resetOnline()
    }
  })
})
