// Annunci scartati: riga «Scartato: <motivo> · <quando>» e scelta dell'elenco per filtro.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import {
  discardedLine,
  splitDiscarded,
} from "../../src/components/Jobs/discarded"

const NOW = new Date("2026-11-10T10:00:00Z")

describe("discardedLine", () => {
  test("motivo con l'etichetta italiana e giorno relativo", () => {
    expect(discardedLine("ruolo", "2026-11-10T08:00:00Z", NOW)).toBe(
      "Scartato: Ruolo · oggi",
    )
    expect(discardedLine("troppo lontano", "2026-11-09T08:00:00Z", NOW)).toBe(
      "Scartato: Troppo lontano · ieri",
    )
    expect(discardedLine("azienda", "2026-10-03T08:00:00Z", NOW)).toBe(
      "Scartato: Azienda · 3 ottobre 2026",
    )
  })

  test("giorno in ora italiana: le 23:30 UTC del 9 sono già il 10", () => {
    expect(discardedLine("ruolo", "2026-11-09T23:30:00Z", NOW)).toBe(
      "Scartato: Ruolo · oggi",
    )
  })

  describe("orario del server senza fuso (SQLite) letto come UTC", () => {
    const before = process.env.TZ
    beforeAll(() => {
      process.env.TZ = "Asia/Tokyo"
    })
    afterAll(() => {
      process.env.TZ = before
    })
    test("le 23:30 del 9 senza fuso sono le 00:30 del 10 a Roma", () => {
      expect(discardedLine("ruolo", "2026-11-09T23:30:00", NOW)).toBe(
        "Scartato: Ruolo · oggi",
      )
    })
  })

  test("valori mancanti non rompono nulla", () => {
    expect(discardedLine(null, null, NOW)).toBe("Scartato")
    expect(discardedLine(undefined, "2026-11-10T08:00:00Z", NOW)).toBe(
      "Scartato · oggi",
    )
    expect(discardedLine("sconosciuto", "non una data", NOW)).toBe(
      "Scartato: sconosciuto",
    )
  })
})

describe("splitDiscarded", () => {
  const items = [
    { match: { status: "nuovo" } },
    { match: { status: "scartato" } },
    { match: null },
  ]
  test("fuori da «Scartati» si vedono solo i non scartati", () => {
    const { shown, discarded } = splitDiscarded(items, false)
    expect(shown).toEqual([items[0], items[2]])
    expect(discarded).toEqual([items[1]])
  })
  test("in «Scartati» si vedono solo gli scartati", () => {
    expect(splitDiscarded(items, true).shown).toEqual([items[1]])
    expect(splitDiscarded([], true)).toEqual({ shown: [], discarded: [] })
  })
})
