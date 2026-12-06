// Andamento del Pannello in SVG semplice (T4, P2): niente recharts nel primo caricamento.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import Trend, {
  trendPoint,
  visibleDays,
} from "../../src/components/Dashboard/Trend"
import { mount, registerDom, unregisterDom } from "./dom"

const days = [
  { day: "2026-11-01", jobs: 4, pertinent: 2, applications: 0 },
  { day: "2026-11-02", jobs: 10, pertinent: 5, applications: 1 },
  { day: "2026-11-03", jobs: 6, pertinent: 3, applications: 2 },
]

describe("Trend", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("tre linee, legenda e massimo dell'asse", () => {
    const view = mount(<Trend days={days} />)
    const box = view.container.querySelector('[data-testid="andamento"]')
    expect(box).not.toBeNull()
    expect(box?.querySelectorAll("polyline").length).toBe(3)
    const text = view.container.textContent ?? ""
    for (const l of ["Annunci rilevati", "Pertinenti", "Candidature", "10"])
      expect(text.includes(l)).toBe(true)
    expect(box?.querySelector("svg")?.getAttribute("role")).toBe("img")
    view.unmount()
  })

  test("con dati solo negli ultimi giorni i giorni vuoti iniziali si tolgono (almeno 7) e i punti si vedono", () => {
    const empty = (n: number) => ({
      day: `2026-10-${String(n).padStart(2, "0")}`,
      jobs: 0,
      pertinent: 0,
      applications: 0,
    })
    const long = [
      ...Array.from({ length: 20 }, (_, i) => empty(i + 1)),
      ...days,
    ]
    expect(visibleDays(long).length).toBe(7) // 20 vuoti + 3 con dati: restano 7, con i 3 giorni a destra
    expect(visibleDays(days).length).toBe(3)
    const view = mount(<Trend days={long} />)
    // un punto tondo per serie e giorno: anche un giorno isolato resta visibile
    expect(
      view.container.querySelectorAll("svg line[stroke-linecap]").length,
    ).toBe(21)
    view.unmount()
  })

  test("i punti restano dentro il riquadro con il margine", () => {
    const first = trendPoint(0, 3, 0, 10)
    const last = trendPoint(2, 3, 10, 10)
    expect(first.x).toBeGreaterThan(0)
    expect(last.x).toBeLessThan(600)
    expect(last.y).toBeGreaterThan(0)
    expect(first.y).toBeLessThan(200)
  })

  test("senza giorni: nessun grafico rotto", () => {
    const view = mount(<Trend days={[]} />)
    expect(view.container.querySelectorAll("polyline").length).toBe(0)
    expect((view.container.textContent ?? "").includes("Nessun dato")).toBe(
      true,
    )
    view.unmount()
  })

  test("tutti zero: le linee restano dentro il riquadro", () => {
    const zero = days.map((d) => ({
      ...d,
      jobs: 0,
      pertinent: 0,
      applications: 0,
    }))
    const view = mount(<Trend days={zero} />)
    const pts =
      view.container.querySelector("polyline")?.getAttribute("points") ?? ""
    expect(pts.includes("NaN")).toBe(false)
    view.unmount()
  })
})
