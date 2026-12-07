// Confronto visivo app contro prototipo (piano ridisegno, R10): il numero di pixel diversi per pagina.
import { describe, expect, test } from "bun:test"
import { confronta, riga } from "../../../scripts/design/confronta.mjs"

const tinta = (r: number, n = 16) =>
  new Uint8Array(Array.from({ length: n }, () => [r, r, r, 255]).flat())

describe("confronta.mjs", () => {
  test("immagini uguali: 0%", () => {
    expect(confronta(tinta(0), tinta(0), 4, 4).percentuale).toBe(0)
  })
  test("un pixel su 16 diverso: 6,25%", () => {
    const b = tinta(0)
    b.set([255, 255, 255, 255], 20)
    const r = confronta(tinta(0), b, 4, 4)
    expect(r.diversi).toBe(1)
    expect(r.percentuale).toBe(6.25)
    expect(Array.from(r.differenza.slice(20, 23))).toEqual([255, 0, 0])
  })
  test("dimensioni diverse: errore", () => {
    expect(() => confronta(tinta(0), tinta(0, 4), 4, 4)).toThrow()
  })
  test("riga della tabella, anche senza riferimento", () => {
    expect(riga("/admin", "#admin", 6.25)).toBe("| /admin | #admin | 6,25% |")
    expect(riga("/monitor", null, null)).toBe("| /monitor | — | — |")
  })
})
