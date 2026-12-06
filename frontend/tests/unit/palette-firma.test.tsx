// Palette e firma (PR «palette-firma»): Invio non apre mai un risultato della query vecchia; la firma in fondo alla barra.
import { describe, expect, test } from "bun:test"
import { renderToStaticMarkup } from "react-dom/server"
import { hitsFor } from "../../src/components/Palette/hitsFor"
import { Firma } from "../../src/components/Sidebar/Firma"

const data = { jobs: [], companies: [], contacts: [] }

describe("risultati del server per la query corrente", () => {
  test("testo scritto = query lanciata: i risultati si vedono", () => {
    expect(hitsFor("assistente", "assistente", false, data)).toBe(data)
  })
  test("scrivo «assistente» ma la query è ancora «ass»: niente risultati vecchi", () => {
    expect(hitsFor("assistente", "ass", false, data)).toBeUndefined()
  })
  test("dati tenuti dalla query precedente (placeholder): niente", () => {
    expect(hitsFor("assistente", "assistente", true, data)).toBeUndefined()
  })
  test("sotto i due caratteri e senza dati: niente, senza errori", () => {
    expect(hitsFor("a", "a", false, data)).toBeUndefined()
    expect(hitsFor("", "", false, undefined)).toBeUndefined()
  })
  test("maiuscole e spazi in fondo non contano", () => {
    expect(hitsFor("  Assistente ", "Assistente", false, data)).toBe(data)
  })
})

describe("firma in fondo alla barra", () => {
  test("testo in italiano, leggibile dagli screen reader", () => {
    const html = renderToStaticMarkup(<Firma />)
    expect(html).toContain("SearchJob · di Volodymyr Ryzhuk")
    expect(html).not.toContain("aria-hidden")
  })
})
