// Pannello (grafica M4): caricamento con skeleton, vuoto, errore con «Riprova», avviso chiave AI mancante.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import type { DashboardOut } from "../../src/client"
import { fakeClock, registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

let DashboardView: typeof import("../../src/components/Dashboard/DashboardView").default

beforeAll(async () => {
  registerDom()
  // recharts misura il contenitore con ResizeObserver, che happy-dom non ha
  ;(globalThis as Record<string, unknown>).ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  DashboardView = (await import("../../src/components/Dashboard/DashboardView"))
    .default
})
afterAll(unregisterDom)

const EMPTY: DashboardOut = {
  days: 30,
  totals: {
    jobs: { value: 0, change: null },
    pertinent: { value: 0, change: null },
    applications: { value: 0, change: null },
  },
  todo: [],
  top_jobs: [],
  trend: [],
  funnel: { inviate: 0, risposte: 0, colloqui: 0, offerte: 0 },
  occupations: { with_requirements: [], without_requirements: [] },
  system: {
    last_search: null,
    next_search: null,
    tokens_month: null,
    cost_month_eur: null,
  },
  errors: [],
  keys: null,
} as unknown as DashboardOut

const base = {
  loading: false,
  error: null as unknown,
  onRetry: () => {},
  days: 30,
  onDays: () => {},
  pertinent: false,
  onPertinent: () => {},
  tasks: [],
  admin: false,
}

describe("Pannello", () => {
  test("in caricamento: segnaposto con skeleton dopo 150 ms", async () => {
    const clock = fakeClock()
    try {
      const m = await mountInRouter(<DashboardView {...base} loading />)
      const box = m.container.querySelector(
        "[data-testid=pannello-in-caricamento]",
      )
      expect(box?.getAttribute("aria-busy")).toBe("true")
      act(() => clock.advance(200))
      expect(
        m.container.querySelectorAll("[data-slot=skeleton]").length,
      ).toBeGreaterThan(0)
      m.unmount()
    } finally {
      clock.restore()
    }
  })

  test("vuoto: invita ad avviare la prima ricerca", async () => {
    const m = await mountInRouter(<DashboardView {...base} data={EMPTY} />)
    const empty = m.container.querySelector("[data-testid=dashboard-vuota]")
    expect(empty?.textContent).toContain("Avvia la prima ricerca")
    expect(m.container.querySelector("[data-testid=stato-sistema]")).toBeNull()
    m.unmount()
  })

  test("errore: avviso con «Riprova» che richiama il caricamento", async () => {
    let retried = 0
    const m = await mountInRouter(
      <DashboardView
        {...base}
        error={new Error("Errore di prova")}
        onRetry={() => retried++}
      />,
    )
    const alert = m.container.querySelector("[role=alert]")
    expect(alert?.textContent).toContain("Non riesco a caricare")
    const retry = Array.from(alert?.querySelectorAll("button") ?? []).find(
      (b) => b.textContent?.trim() === "Riprova",
    )
    expect(retry).toBeDefined()
    act(() => retry?.click())
    expect(retried).toBe(1)
    m.unmount()
  })

  test("amministratore senza chiavi: un solo avviso in linea con il link", async () => {
    const m = await mountInRouter(
      <DashboardView {...base} admin data={{ ...EMPTY, keys: [] }} />,
    )
    const warn = m.container.querySelector("[data-testid=avviso-chiave]")
    expect(warn?.textContent).toContain("Manca la chiave AI")
    const link = warn?.querySelector("a")
    expect(link?.textContent).toBe("Aggiungi in Impostazioni")
    expect(link?.getAttribute("href")).toBe("/settings/sistema")
    expect(
      m.container.querySelector("[data-testid=dashboard-chiavi]"),
    ).toBeNull()
    m.unmount()
  })

  test("con una chiave o per chi non è amministratore: nessun avviso", async () => {
    const withKey = {
      ...EMPTY,
      keys: [{ id: "k1", label: "Personale", service_name: "openai" }],
    } as DashboardOut
    const m = await mountInRouter(
      <DashboardView {...base} admin data={withKey} />,
    )
    expect(m.container.querySelector("[data-testid=avviso-chiave]")).toBeNull()
    await m.rerender(<DashboardView {...base} data={EMPTY} />)
    expect(m.container.querySelector("[data-testid=avviso-chiave]")).toBeNull()
    m.unmount()
  })
})
