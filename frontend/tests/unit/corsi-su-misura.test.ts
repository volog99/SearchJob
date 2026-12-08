import { describe, expect, test } from "bun:test"

import {
  courseFacts,
  linksByGap,
  parseBudget,
  priceLabel,
  scoreLines,
} from "../../src/components/Profile/courseText"

describe("corsi su misura", () => {
  test("ciò che manca è «non indicato»", () => {
    expect(priceLabel({ free: false })).toBe("prezzo non indicato")
    expect(courseFacts({})).toBe("durata non indicata · modalità non indicata")
  })
  test("cifre scritte", () => {
    expect(priceLabel({ free: true, price_eur: 10 })).toBe(
      "gratuito/finanziato",
    )
    expect(priceLabel({ free: false, price_eur: 0 })).toBe("0 €")
    expect(
      courseFacts({
        hours: 40,
        mode: "presenza",
        place: "Bergamo",
        certificate: "ITS",
      }),
    ).toBe("40 ore · in presenza, Bergamo · titolo: ITS")
  })
  test("le voci del punteggio in parole e percentuale", () => {
    expect(scoreLines({ prezzo: 1, pertinenza: 0.5 })).toEqual([
      "pertinenza 50%",
      "prezzo 100%",
    ])
    expect(scoreLines({})).toEqual([])
  })
  test("un gruppo di link per competenza", () => {
    const link = (gap: string, name: string) => ({ gap, name, url: "u" })
    expect(
      linksByGap([link("a", "edX"), link("b", "edX"), link("a", "Federica")]),
    ).toEqual([
      ["a", [link("a", "edX"), link("a", "Federica")]],
      ["b", [link("b", "edX")]],
    ])
  })
  test("tetto vuoto = nessun tetto, testo non valido non si salva", () => {
    expect(parseBudget("  ")).toBeNull()
    expect(parseBudget("150,5")).toBe(150.5)
    expect(parseBudget("1.500")).toBe(1500)
    expect(parseBudget("12.000,50")).toBe(12000.5)
    expect(parseBudget("150.5")).toBe(150.5)
    expect(parseBudget("-1")).toBeUndefined()
    expect(parseBudget("tanto")).toBeUndefined()
  })
})
