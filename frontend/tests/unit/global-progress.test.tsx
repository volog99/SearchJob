// Barra globale di avanzamento (piano M3 T3.1): compare quando qualcosa carica e sparisce 400 ms dopo la fine.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { GlobalProgressBar } from "../../src/components/Common/GlobalProgress"
import { fakeClock, mount, registerDom, unregisterDom } from "./dom"

const bar = (el: HTMLElement) =>
  el.querySelector('[role="progressbar"][aria-label="Caricamento"]')

describe("GlobalProgressBar", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("attiva: barra visibile con ruolo ed etichetta", () => {
    const view = mount(<GlobalProgressBar active />)
    expect(bar(view.container)).not.toBeNull()
    expect(bar(view.container)?.getAttribute("data-state")).toBe("loading")
    view.unmount()
  })

  test("inattiva dall'inizio: niente barra", () => {
    const view = mount(<GlobalProgressBar active={false} />)
    expect(bar(view.container)).toBeNull()
    view.unmount()
  })

  test("a fine caricamento si completa e sparisce dopo 400 ms", () => {
    const clock = fakeClock()
    try {
      const view = mount(<GlobalProgressBar active />)
      view.rerender(<GlobalProgressBar active={false} />)
      expect(bar(view.container)?.getAttribute("data-state")).toBe("done")
      clock.advance(399)
      expect(bar(view.container)).not.toBeNull()
      clock.advance(1)
      expect(bar(view.container)).toBeNull()
      view.unmount()
    } finally {
      clock.restore()
    }
  })
})
