// Test unitari (bun test) del saldo nel riquadro «Chiavi API» della Dashboard.
import { describe, expect, test } from "bun:test"

import {
  dashboardBalance,
  UNKNOWN,
} from "../../src/components/Dashboard/apiKeysFormat"

describe("saldo nel riquadro Chiavi API", () => {
  test("sconosciuto o vuoto: trattino", () => {
    expect(dashboardBalance({}).text).toBe(UNKNOWN)
    expect(dashboardBalance(null).text).toBe(UNKNOWN)
    expect(dashboardBalance(undefined).text).toBe(UNKNOWN)
    expect(dashboardBalance({ source: "servizio", value: null }).text).toBe(
      UNKNOWN,
    )
  })

  test("stima: importo in euro marcato come stimato", () => {
    const out = dashboardBalance({ source: "stima", value: 8, unit: "EUR" })
    expect(out.text).toBe("8,00 €")
    expect(out.estimated).toBe(true)
    expect(out.warn).toBe(false)
    expect(
      dashboardBalance({ source: "stima", value: 0, below_zero: true }).warn,
    ).toBe(true)
  })

  test("saldo del servizio: non stimato, con la sua unità", () => {
    const usd = dashboardBalance({
      source: "servizio",
      value: 3.5,
      unit: "USD",
    })
    expect(usd.text).toBe("3,50 $")
    expect(usd.estimated).toBeUndefined()
    expect(
      dashboardBalance({
        source: "servizio",
        value: 120,
        limit: 10000,
        unit: "crediti",
        low: true,
      }),
    ).toEqual({ text: "120 / 10.000 crediti", warn: true })
  })

  test("modelli locali: gratis", () => {
    expect(dashboardBalance({ source: "gratis" }).text).toBe("gratis")
  })
})
