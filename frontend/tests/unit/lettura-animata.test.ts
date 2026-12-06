// F36: la lettura animata mostra quante parole sono già «lette», senza animare se l'utente lo preferisce.
import { describe, expect, test } from "bun:test"

import {
  boxStyle,
  needsCheck,
  readingNote,
  rowsShown,
  visibleWords,
} from "../../src/components/Profile/readingPlan"

describe("parole mostrate", () => {
  test("crescono con il tempo fino al totale", () => {
    expect(visibleWords(0, 40, 2000, false)).toBe(0)
    expect(visibleWords(1000, 40, 2000, false)).toBe(20)
    expect(visibleWords(5000, 40, 2000, false)).toBe(40)
  })
  test("con «meno movimento» si vede tutto subito", () => {
    expect(visibleWords(0, 40, 2000, true)).toBe(40)
  })
  test("nessuna parola, nessun errore", () => {
    expect(visibleWords(500, 0, 2000, false)).toBe(0)
    expect(visibleWords(500, 5, 0, false)).toBe(5)
  })
})

test("il riquadro è in percentuale della pagina", () => {
  expect(boxStyle({ x: 0.1, y: 0.25, w: 0.2, h: 0.05 })).toEqual({
    left: "10%",
    top: "25%",
    width: "20%",
    height: "5%",
  })
})

describe("nota sul metodo di lettura", () => {
  test("dice da dove vengono le parole, senza promettere ciò che non c'è", () => {
    expect(readingNote("testo", 12)).toBe("12 parole lette dal file.")
    expect(readingNote("ocr", 1)).toBe("1 parola letta con l'OCR del PC.")
    expect(readingNote("nessuna", 0)).toBe(
      "Per vedere le parole sulla pagina serve l'OCR (Tesseract): la pagina si vede, le parole no.",
    )
    expect(readingNote("testo", 0)).toBe(
      "Nessuna parola letta su questa pagina.",
    )
  })
})

describe("righe dei dati che compaiono mentre la lettura passa (R7b)", () => {
  test("una riga per volta, in proporzione ai dati già accesi sulla pagina", () => {
    expect(rowsShown(0, 4, 8, false)).toBe(0)
    expect(rowsShown(4, 4, 8, false)).toBe(2)
    expect(rowsShown(8, 4, 8, false)).toBe(4)
  })
  test("senza dati sulla pagina o con «meno movimento» le righe ci sono tutte", () => {
    expect(rowsShown(0, 3, 0, false)).toBe(3)
    expect(rowsShown(0, 3, 8, true)).toBe(3)
  })
})

describe("dati da verificare", () => {
  const found = [
    { section: "attestati", label: "Numero", value: "NON-NEL-FILE" },
    { section: "work", label: "Ruolo", value: "Autista" },
  ]
  test("una proposta ha da verificare i valori suoi che la pagina non riporta", () => {
    expect(
      needsCheck(
        { path: "attestati", value: { nome: "Corso", numero: "NON-NEL-FILE" } },
        found,
      ),
    ).toBe(true)
    expect(
      needsCheck({ path: "attestati", value: { nome: "Corso" } }, found),
    ).toBe(false)
    expect(
      needsCheck({ path: "skills", value: { name: "Autista" } }, found),
    ).toBe(false) // altra sezione
  })
})
