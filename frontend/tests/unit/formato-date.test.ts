import { afterEach, describe, expect, test } from "bun:test"
import { saveDateFormat } from "../../src/lib/dateFormat"
import { formatDate, formatDateTime } from "../../src/lib/dates"

afterEach(() => saveDateFormat("numerico"))

describe("formato delle date", () => {
  test("di serie è numerico", () => {
    expect(formatDate("2026-11-24T10:30:00+00:00")).toBe("24/11/2026")
  })
  test("esteso", () => {
    saveDateFormat("esteso")
    expect(formatDate("2026-12-03T10:30:00+00:00")).toBe("3 dic 2026")
    expect(formatDateTime("2026-12-03T10:30:00+00:00")).toBe(
      "3 dic 2026, 11:30",
    )
  })
  test("iso", () => {
    saveDateFormat("iso")
    expect(formatDate("2026-12-03T10:30:00+00:00")).toBe("2026-12-03")
    expect(formatDateTime("2026-12-03T10:30:00+00:00")).toBe(
      "2026-12-03, 11:30",
    )
  })
  test("un testo non leggibile resta com'è", () => {
    saveDateFormat("iso")
    expect(formatDate("boh")).toBe("boh")
  })
})
