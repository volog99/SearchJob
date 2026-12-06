// Palette e firma (PR «palette-firma»): Invio non apre mai un risultato della query vecchia; la firma in fondo alla barra.
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { renderToStaticMarkup } from "react-dom/server"
import { hitsFor, isSearching } from "../../src/components/Palette/hitsFor"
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

describe("«Cerco…» durante la scrittura", () => {
  test("durante il debounce (testo diverso dalla query) si cerca già", () => {
    expect(isSearching("assistente", "ass", false)).toBe(true)
  })
  test("richiesta in volo: si cerca; a riposo o sotto 2 caratteri: no", () => {
    expect(isSearching("ass", "ass", true)).toBe(true)
    expect(isSearching("ass", "ass", false)).toBe(false)
    expect(isSearching("a", "", false)).toBe(false)
  })
  test("il componente usa hitsFor e isSearching, mai results.data direttamente", () => {
    const src = readFileSync(
      new URL(
        "../../src/components/Palette/CommandPalette.tsx",
        import.meta.url,
      ),
      "utf8",
    )
    expect(src).toContain("hitsFor(")
    expect(src).toContain("isSearching(")
    // l'unico uso è l'ultimo argomento di hitsFor
    expect(src.match(/results\.data/g)?.length).toBe(1)
    expect(src).toMatch(/hitsFor\([^)]*results\.data\)/)
  })
})

describe("firma in fondo alla barra", () => {
  test("con la barra ridotta resta per gli screen reader (sr-only), non nascosta", () => {
    const html = renderToStaticMarkup(<Firma />)
    expect(html).toContain("group-data-[collapsible=icon]:sr-only")
    expect(html).not.toContain("aria-hidden")
  })
  test("allineata all'avatar e con respiro dal bordo basso", () => {
    const html = renderToStaticMarkup(<Firma />)
    expect(html).toContain("px-2.5")
    expect(html).toContain("pb-1")
  })
  test("testo in italiano, leggibile dagli screen reader", () => {
    const html = renderToStaticMarkup(<Firma />)
    expect(html).toContain("SearchJob · di Volodymyr Ryzhuk")
    expect(html).not.toContain("aria-hidden")
  })
})
