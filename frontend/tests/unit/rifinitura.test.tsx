// Rifinitura (T5): lo scheletro compare solo dopo 200 ms (niente lampi sui caricamenti veloci).
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { PageLoading } from "../../src/components/Common/PageState"
import { fakeClock, mount, registerDom, unregisterDom } from "./dom"

describe("PageLoading", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("prima dei 200 ms solo il testo per i lettori di schermo, poi lo scheletro", () => {
    const clock = fakeClock()
    const view = mount(<PageLoading />)
    const box = () =>
      view.container.querySelector('[data-testid="pagina-in-caricamento"]')
    expect(box()?.getAttribute("aria-busy")).toBe("true")
    expect(box()?.querySelectorAll('[data-slot="skeleton"]').length).toBe(0)
    clock.advance(150)
    expect(box()?.querySelectorAll('[data-slot="skeleton"]').length).toBe(0)
    clock.advance(50)
    expect(
      box()?.querySelectorAll('[data-slot="skeleton"]').length,
    ).toBeGreaterThan(0)
    view.unmount()
    clock.restore()
  })
})
