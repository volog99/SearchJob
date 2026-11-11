// Crea CV (piano M6): niente scorrimento laterale a 390 px, anteprima A4 in scala,
// indicatore di salvataggio accanto al titolo e fasi sotto «Genera PDF e DOCX».
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"

import {
  A4_WIDTH,
  cvPhases,
  sheetScale,
} from "../../src/components/CvStudio/sheet"

const SRC = join(import.meta.dir, "../../src")
const source = (p: string) => readFileSync(join(SRC, p), "utf8")

describe("anteprima A4 in scala", () => {
  test("il foglio è largo 794 px e si riduce per entrare nello spazio", () => {
    expect(A4_WIDTH).toBe(794)
    expect(sheetScale(794)).toBe(1)
    expect(sheetScale(1200)).toBe(1) // mai ingrandito
    expect(sheetScale(358)).toBeCloseTo(0.451, 2) // 390 px meno i margini
    expect(sheetScale(0)).toBe(1) // larghezza non ancora misurata
  })
  test("CvPreview: contenitore che nasconde l'eccesso, foglio con transform", () => {
    const preview = source("components/CvStudio/CvPreview.tsx")
    expect(preview).toContain("overflow-hidden")
    expect(preview).toContain("sheetScale(")
    expect(preview).toMatch(/transform: `scale\(/)
    expect(preview).toContain('data-testid="anteprima-cv"')
    expect(preview).not.toContain("h-[1000px]")
  })
})

describe("colonne dello studio", () => {
  const page = source("routes/_layout/cv.tsx")
  test("tre colonne che vanno a capo sotto xl, senza griglia a frazioni", () => {
    expect(page).not.toContain("lg:grid-cols-[5fr_6fr_4fr]")
    expect(page).toMatch(/flex-wrap/)
    expect(page).toMatch(/xl:/)
    expect(page).toMatch(/min-w-0/) // le colonne si restringono invece di spingere fuori
  })
  test("salvataggio automatico accanto al titolo, niente pulsante «Salvato»", () => {
    expect(page).toMatch(/<SaveStatus|<SaveIndicator/)
    expect(page).not.toContain('"Salvato"')
    expect(page).not.toContain("Salva modifiche")
    expect(page).toContain("<Phases")
    expect(page).toContain("cvPhases(")
  })
})

describe("fasi della generazione", () => {
  test("in attesa: nessuna fase", () => {
    expect(cvPhases({ status: "idle" })).toEqual([])
  })
  test("durante: «Impagino» in corso, le altre in attesa", () => {
    const items = cvPhases({ status: "pending" })
    expect(items.map((i) => i.label)).toEqual([
      "Impagino",
      "Controllo di fedeltà",
      "PDF",
      "DOCX",
    ])
    expect(items.map((i) => i.state)).toEqual([
      "running",
      "pending",
      "pending",
      "pending",
    ])
  })
  test("fatto: tutte fatte, con i documenti disponibili", () => {
    const items = cvPhases({
      status: "success",
      cv: { pdf_document_id: "p", docx_document_id: null },
    })
    expect(items.map((i) => i.state)).toEqual(["done", "done", "done", "error"])
    expect(items[3].detail).toBe("non prodotto")
  })
  test("errore: la fase in corso segna l'errore con il motivo", () => {
    const items = cvPhases({ status: "error", error: "rete assente" })
    expect(items[0].state).toBe("error")
    expect(items[0].detail).toBe("rete assente")
  })
})
