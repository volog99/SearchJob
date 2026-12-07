import { describe, expect, test } from "bun:test"

import {
  courseFacts,
  parseBudget,
  priceLabel,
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
  test("tetto vuoto = nessun tetto, testo non valido non si salva", () => {
    expect(parseBudget("  ")).toBeNull()
    expect(parseBudget("150,5")).toBe(150.5)
    expect(parseBudget("-1")).toBeUndefined()
    expect(parseBudget("tanto")).toBeUndefined()
  })
})
