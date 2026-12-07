import { afterEach, describe, expect, test } from "bun:test"
import {
  adoptDateFormat,
  readDateFormat,
  saveDateFormat,
} from "../../src/lib/dateFormat"
import { formatTime } from "../../src/lib/dates"

afterEach(() => saveDateFormat("numerico"))

describe("formato delle date per utente", () => {
  test("quello dell'utente diventa quello del browser", () => {
    adoptDateFormat("iso")
    expect(readDateFormat()).toBe("iso")
  })
  test("vuoto o sconosciuto: il formato di serie", () => {
    adoptDateFormat("iso")
    adoptDateFormat(undefined)
    expect(readDateFormat()).toBe("numerico")
    adoptDateFormat("esteso")
    adoptDateFormat("strano")
    expect(readDateFormat()).toBe("numerico")
  })
})

describe("ora di apertura della cassaforte", () => {
  test("ora di Roma, a due cifre", () => {
    expect(formatTime("2026-12-03T08:12:00+00:00")).toBe("09:12")
    expect(formatTime("2026-06-03T08:05:00")).toBe("10:05")
  })
  test("un testo non leggibile resta com'è", () => {
    expect(formatTime("boh")).toBe("boh")
  })
})
