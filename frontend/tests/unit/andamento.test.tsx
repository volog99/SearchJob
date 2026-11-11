// Andamento del Pannello in SVG semplice (T4, P2): niente recharts nel primo caricamento.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import Trend from "../../src/components/Dashboard/Trend"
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
