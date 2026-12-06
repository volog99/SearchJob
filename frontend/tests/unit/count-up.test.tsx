// CountUp, Phases e PageHeader (piano M2 T2.3): numeri che salgono in 600 ms, fasi con icona e intestazione.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { renderToStaticMarkup } from "react-dom/server"

import CountUp, {
  easeOut,
  formatCount,
} from "../../src/components/Common/CountUp"
import PageHeader from "../../src/components/Common/PageHeader"
import Phases from "../../src/components/Common/Phases"
import { Button } from "../../src/components/ui/button"
import {
  fakeClock,
  mount,
  registerDom,
  setReducedMotion,
  unregisterDom,
} from "./dom"

describe("CountUp", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("formato italiano e curva ease-out", () => {
    expect(formatCount(1234)).toBe("1.234")
    expect(formatCount(0)).toBe("0")
    expect(easeOut(0)).toBe(0)
    expect(easeOut(1)).toBe(1)
    expect(easeOut(0.5)).toBeGreaterThan(0.5)
  })

  test("con «riduci movimento» il valore finale è subito a schermo", () => {
    setReducedMotion(true)
    const view = mount(<CountUp value={1234} />)
    expect(view.container.textContent).toBe("1.234")
    view.unmount()
  })

  test("senza: parte da 0, cresce e dopo 600 ms vale 1.234", () => {
    setReducedMotion(false)
    const clock = fakeClock()
    try {
      const view = mount(<CountUp value={1234} />)
      const text = () => view.container.textContent ?? ""
      expect(text()).toBe("0")
      clock.advance(300)
      const mid = Number(text().replace(".", ""))
      expect(mid).toBeGreaterThan(0)
      expect(mid).toBeLessThan(1234)
      clock.advance(300)
      expect(text()).toBe("1.234")
      expect(view.container.innerHTML).toContain("tabular-nums")
      view.unmount()
    } finally {
      clock.restore()
    }
  })

  test("format riceve il numero", () => {
    setReducedMotion(true)
    const view = mount(<CountUp value={42} format={(n) => `${n} €`} />)
    expect(view.container.textContent).toBe("42 €")
    view.unmount()
  })
})

describe("Phases", () => {
  test("icona per stato e aria-current sulla fase in corso", () => {
    const html = renderToStaticMarkup(
      <Phases
        items={[
          { label: "Leggo il CV", state: "done", detail: "2 s" },
          { label: "Cerco gli annunci", state: "running" },
          { label: "Calcolo il punteggio", state: "pending" },
          {
            label: "Invio",
            state: "error",
            detail: "Il server non ha risposto",
          },
        ]}
      />,
    )
    expect(html).toContain("lucide-check")
    expect(html).toContain("animate-spin")
    expect(html).toContain("lucide-circle")
    expect(html).toContain("lucide-x")
    expect(html.match(/aria-current="step"/g)).toHaveLength(1)
    expect(html).toMatch(/aria-current="step"[^>]*>[\s\S]*?Cerco gli annunci/)
    expect(html).toContain("Il server non ha risposto")
  })

  test("elenco vuoto: nessun errore", () => {
    expect(renderToStaticMarkup(<Phases items={[]} />)).toContain("<ol")
  })
})

describe("PageHeader", () => {
  test("h1, riga muta e azioni a destra", () => {
    const html = renderToStaticMarkup(
      <PageHeader
        title="Annunci"
        subtitle="128 trovati, 12 nuovi"
        actions={<Button>Avvia la ricerca</Button>}
      />,
    )
    expect(html).toMatch(/<h1[^>]*>Annunci<\/h1>/)
    expect(html).toMatch(/text-foreground-secondary[^>]*>128 trovati, 12 nuovi/)
    expect(html).toMatch(/<div[^>]*justify-between[\s\S]*<button/)
  })

  test("solo il titolo: niente riga muta né contenitore delle azioni", () => {
    const html = renderToStaticMarkup(<PageHeader title="Profilo" />)
    expect(html).toContain("Profilo")
    expect(html).not.toContain("<p")
  })
})
