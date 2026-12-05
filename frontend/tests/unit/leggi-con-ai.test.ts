// Documenti con il provider scelto (spec Provider AI liberi §3, §5.1): etichette «Letto con…» e pulsante
// «Leggi con l'AI» sui documenti letti male o in attesa di conferma.
import { describe, expect, test } from "bun:test"

import type { DocumentPublic } from "../../src/client"
import { CATEGORY } from "../../src/components/Profile/documentKind"
import { readsBadly } from "../../src/components/Profile/ReadWithAi"
import { readingQuality } from "../../src/components/Profile/UploadSummaryDialog"

const doc = (over: Partial<DocumentPublic>) =>
  ({
    id: "d",
    original_name: "foto.png",
    archive_name: null,
    category: null,
    doc_type: null,
    side: null,
    group_id: null,
    expiry: null,
    status: "analizzato",
    status_message: null,
    created_at: "2026-12-05T10:00:00",
    ...over,
  }) as DocumentPublic

describe("lettura con l'AI", () => {
  test("l'etichetta dice dove e che cosa è partito", () => {
    const q = (read_method: string) =>
      readingQuality({ ...doc({ read_method }), proposals: [] } as never)
    expect(q("ai_locale")).toBe("Letto con l'AI sul PC")
    expect(q("ai_testo")).toBe("Letto con l'AI in cloud (solo il testo)")
    expect(q("ai_immagine")).toBe("Letto con l'AI in cloud (anche l'immagine)")
    expect(q("testo+ai_testo")).toBe(
      "Pagine scansionate lette con l'AI in cloud (solo il testo)",
    )
  })

  test("un documento da confermare lo dice, senza campi riempiti", () => {
    expect(
      readingQuality({
        ...doc({ status: "da_confermare" }),
        proposals: [],
      } as never),
    ).toContain("Da confermare")
  })

  test("«Leggi con l'AI» solo sui documenti letti male o non analizzati", () => {
    expect(readsBadly(doc({ status: "da_confermare" }))).toBe(true)
    expect(readsBadly(doc({ status: "errore" }))).toBe(true)
    expect(readsBadly(doc({ read_method: "ocr", ocr_confidence: 41 }))).toBe(
      true,
    )
    expect(readsBadly(doc({ read_method: "ocr", ocr_confidence: 88 }))).toBe(
      false,
    )
    expect(readsBadly(doc({}))).toBe(false) // campi vuoti: nessun errore
  })

  test("la Salute non dice più «solo sul PC»", () => {
    expect(CATEGORY.salute).toBe("Salute")
  })
})
