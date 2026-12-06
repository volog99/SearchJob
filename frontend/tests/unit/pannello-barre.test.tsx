// Mini-barre nei riquadri dei numeri del Pannello (R9b): 6 px, altezza fino a 30 px, l'ultima in risalto.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

let Spark: typeof import("../../src/components/Dashboard/Totals").Spark
let Totals: typeof import("../../src/components/Dashboard/Totals").default

beforeAll(async () => {
  registerDom()
  const mod = await import("../../src/components/Dashboard/Totals")
  Spark = mod.Spark
  Totals = mod.default
})
afterAll(unregisterDom)

describe("Spark", () => {
  test("altezze in proporzione al massimo, minimo 2 px, ultima barra in risalto", async () => {
    const m = await mountInRouter(
      <Spark values={[0, 5, 10]} label="Ultimi 7 giorni" />,
    )
    const bars = [...m.container.querySelectorAll("i")]
    expect(bars.map((b) => b.style.height)).toEqual(["2px", "15px", "30px"])
    expect(bars[2].className).toContain("bg-foreground")
    expect(bars[0].className).not.toContain("bg-foreground")
    expect(
      m.container.querySelector("[role=img]")?.getAttribute("aria-label"),
    ).toBe("Ultimi 7 giorni: 0, 5, 10")
    m.unmount()
  })

  test("senza dati (profilo vuoto) non disegna nulla e non rompe", async () => {
    const m = await mountInRouter(<Spark values={[]} label="x" />)
    expect(m.container.querySelector("[data-testid=mini-barre]")).toBeNull()
    m.unmount()
  })

  test("tutti zeri: barre basse, nessuna divisione per zero", async () => {
    const m = await mountInRouter(<Spark values={[0, 0, 0]} label="x" />)
    const heights = [...m.container.querySelectorAll("i")].map(
      (b) => b.style.height,
    )
    expect(heights).toEqual(["2px", "2px", "2px"])
    m.unmount()
  })
})

describe("Totals con l'andamento", () => {
  const total = (value: number) => ({ value, change: null })
  const totals = {
    jobs: total(14),
    pertinent: total(3),
    applications: total(2),
  }

  test("tre riquadri, tre serie di barre sugli ultimi 7 giorni", async () => {
    const days = Array.from({ length: 10 }, (_, i) => ({
      jobs: i,
      pertinent: 1,
      applications: i % 2,
    }))
    const m = await mountInRouter(<Totals totals={totals} days={days} />)
    const sparks = m.container.querySelectorAll("[data-testid=mini-barre]")
    expect(sparks.length).toBe(3)
    expect(sparks[0].querySelectorAll("i").length).toBe(7)
    m.unmount()
  })

  test("senza andamento i numeri restano e non ci sono barre", async () => {
    const m = await mountInRouter(<Totals totals={totals} />)
    expect(m.container.textContent).toContain("Annunci rilevati")
    expect(m.container.querySelector("[data-testid=mini-barre]")).toBeNull()
    m.unmount()
  })
})
