// Difetti della prova reale P5: niente «solo il testo» se l'OCR non ha letto nulla (D3), la domanda di conferma non è
// un'azione non riuscita (D4), l'etichetta dice dove è stato analizzato il testo (D5).
import { describe, expect, test } from "bun:test"

import { ActionsService } from "../../src/client"
import { consentChoices } from "../../src/components/Profile/ConsentDialog"
import {
  asksForImage,
  noOcrText,
} from "../../src/components/Profile/ReadWithAi"
import { readingQuality } from "../../src/components/Profile/UploadSummaryDialog"
import { installActionLog } from "../../src/lib/actionLog"

const doc = (over: Record<string, unknown>) =>
  ({
    original_name: "foto.png",
    status: "analizzato",
    ocr_confidence: null,
    read_method: null,
    ...over,
  }) as never

describe("foto senza testo OCR", () => {
  test("si riconosce dai valori dell'OCR", () => {
    expect(noOcrText(doc({ read_method: "ocr", ocr_confidence: 0 }))).toBe(true)
    expect(noOcrText(doc({}))).toBe(true) // senza Tesseract
    expect(noOcrText(doc({ read_method: "ocr", ocr_confidence: 31 }))).toBe(
      false,
    )
    expect(
      noOcrText(doc({ original_name: "cv.pdf", read_method: "testo" })),
    ).toBe(false)
    expect(noOcrText(doc({ original_name: "a.docx" }))).toBe(false)
  })

  test("anche le foto HEIC del telefono sono foto", () => {
    for (const name of ["carta.heic", "carta.HEIF"]) {
      expect(noOcrText(doc({ original_name: name }))).toBe(true)
      expect(
        asksForImage(
          doc({ original_name: name, ocr_confidence: 31, read_method: "ocr" }),
          true,
        ),
      ).toBe(true)
    }
  })

  test("PDF scansionato senza testo: la finestra immagine si apre", () => {
    const scan = {
      original_name: "scan.pdf",
      read_method: "ocr",
      ocr_confidence: 0,
    }
    expect(asksForImage(doc(scan), true)).toBe(true)
    expect(asksForImage(doc(scan), false)).toBe(false) // lettore sul PC
    expect(asksForImage(doc({ ...scan, ocr_confidence: 41 }), true)).toBe(false)
    expect(asksForImage(doc({ ...scan, cloud_image_ok: true }), true)).toBe(
      false,
    )
    expect(asksForImage(doc({ ...scan, status: "da_confermare" }), true)).toBe(
      false,
    )
  })

  test("la finestra non propone l'invio del solo testo", () => {
    for (const ask of ["identita", "immagine"] as const) {
      const all = consentChoices(ask, false)
      const image = consentChoices(ask, true)
      expect(image.length).toBe(all.length - 1)
      expect(image.every((c) => c.consent.includes("immagine"))).toBe(true)
    }
  })
})

describe("registro delle azioni", () => {
  const rejected = async (data: unknown) => {
    const original = ActionsService.logAction
    let calls = 0
    ActionsService.logAction = (() => {
      calls += 1
      return Promise.resolve({ data: null })
    }) as never
    let onError: (e: unknown) => Promise<unknown> = async () => {}
    installActionLog({
      interceptors: {
        response: {
          use: (_ok: unknown, ko: typeof onError) => {
            onError = ko
          },
        },
      },
    } as never)
    await onError({
      config: { method: "post", url: "/api/v1/documents/d1/analyze" },
      response: { status: 409, data },
    }).catch(() => {})
    ActionsService.logAction = original
    return calls
  }

  test("la domanda di conferma non è un errore", async () => {
    expect(
      await rejected({ detail: "Serve la conferma", ask: "identita" }),
    ).toBe(0)
  })

  test("un altro conflitto resta registrato", async () => {
    expect(await rejected({ detail: "Cassaforte chiusa" })).toBe(1)
  })
})

describe("dove è stato analizzato il testo", () => {
  const q = (over: Record<string, unknown>) => readingQuality(doc(over))
  test("l'etichetta lo dice anche con l'OCR sicuro", () => {
    expect(q({ ocr_confidence: 95, analyzed_on: "cloud" })).toBe(
      "Lettura buona · testo analizzato in cloud",
    )
    expect(q({ ocr_confidence: 95, analyzed_on: "pc" })).toBe(
      "Lettura buona · testo analizzato sul PC",
    )
    expect(q({ ocr_confidence: 95 })).toBe("Lettura buona")
    expect(q({ read_method: "ai_testo", analyzed_on: "cloud" })).toBe(
      "Letto con l'AI in cloud (solo il testo)",
    )
    expect(q({ read_method: "ai_locale", analyzed_on: "cloud" })).toBe(
      "Letto con l'AI sul PC · testo analizzato in cloud",
    )
  })
})
