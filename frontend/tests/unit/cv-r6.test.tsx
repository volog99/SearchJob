// R6 (F43, F44): modelli, livelli QCER e «Rendi più concreto» (il testo nuovo nasce solo dalla risposta).
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import {
  EXTRA_SECTIONS,
  QCER,
} from "../../src/components/CvStudio/StudioEditor"
import { STYLES } from "../../src/components/CvStudio/sheet"

const SRC = join(import.meta.dir, "../../src")
const source = (p: string) => readFileSync(join(SRC, p), "utf8")

describe("modelli del CV", () => {
  test("il modello a due colonne c'è e dice che è solo per la carta", () => {
    const stampa = STYLES.find((s) => s.id === "stampa")
    expect(stampa?.label).toBe("Per stampare")
    expect(stampa?.hint).toContain("solo carta")
  })
  test("ATS essenziale e Moderno hanno una colonna", () => {
    for (const id of ["ats", "moderno"])
      expect(STYLES.find((s) => s.id === id)?.hint).toContain("una colonna")
  })
})

describe("sezioni e lingue", () => {
  test("le sezioni nuove sono sei, come nel backend", () => {
    expect(EXTRA_SECTIONS).toEqual([
      "projects",
      "volunteer",
      "publications",
      "interests",
      "references",
      "custom",
    ])
  })
  test("livelli QCER da A1 a C2 più madrelingua", () => {
    expect(QCER).toEqual(["A1", "A2", "B1", "B2", "C1", "C2", "Madrelingua"])
  })
  test("ogni sezione ha un'etichetta nell'indice", () => {
    const labels = source("components/CvStudio/SectionOrder.tsx")
    for (const id of EXTRA_SECTIONS) expect(labels).toContain(`${id}:`)
  })
})

describe("«Rendi più concreto»", () => {
  const dialog = source("components/CvStudio/EnrichDialog.tsx")
  test("chiede solo per l'esperienza e il punto scelti", () => {
    expect(dialog).toContain("esperienza: scope.esperienza")
    expect(dialog).toContain("punto: scope.punto")
  })
  test("senza risposta non si scrive: il pulsante resta spento", () => {
    expect(dialog).toContain("!Object.values(replies).some((r) => r.trim())")
  })
  test("mostra Prima e Dopo e segna il punto nato dalla risposta", () => {
    expect(dialog).toContain("<b>Prima</b>")
    expect(dialog).toContain("<b>Dopo</b>")
    expect(dialog).toContain("dalla tua risposta")
  })
})
