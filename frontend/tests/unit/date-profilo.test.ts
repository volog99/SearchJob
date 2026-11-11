// Date del profilo in italiano (T5, G20): «apr 2018 – giu 2026», mai «2018-04 – 2026-06».
import { describe, expect, test } from "bun:test"

import { formatMonthYear, formatPeriod } from "../../src/lib/dates"

describe("formatMonthYear", () => {
  test("anno-mese, data intera e solo anno", () => {
    expect(formatMonthYear("2018-04")).toBe("apr 2018")
    expect(formatMonthYear("2026-06-15")).toBe("giu 2026")
    expect(formatMonthYear("2019")).toBe("2019")
  })
  test("testo libero resta com'è", () => {
    expect(formatMonthYear("primavera 2020")).toBe("primavera 2020")
  })
})

describe("formatPeriod", () => {
  test("inizio e fine", () => {
    expect(formatPeriod("2018-04", "2026-06")).toBe("apr 2018 – giu 2026")
  })
  test("senza fine: «oggi»; senza nulla: vuoto", () => {
    expect(formatPeriod("2018-04", null)).toBe("apr 2018 – oggi")
    expect(formatPeriod(undefined, undefined)).toBe("")
    expect(formatPeriod(null, "2020-01")).toBe("? – gen 2020")
  })
})

import { overdueText } from "../../src/lib/dates"

describe("overdueText (G24)", () => {
  test("scaduta da N giorni, oggi o nel futuro: nulla", () => {
    expect(overdueText("2026-11-01", "2026-11-11")).toBe("Scaduta da 10 giorni")
    expect(overdueText("2026-11-10", "2026-11-11")).toBe("Scaduta da 1 giorno")
    expect(overdueText("2026-11-11", "2026-11-11")).toBe("")
    expect(overdueText("2026-12-01", "2026-11-11")).toBe("")
    expect(overdueText("", "2026-11-11")).toBe("")
  })
})
