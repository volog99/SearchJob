// Test unitari (bun test) dei difetti della prova manuale: messaggi, orari e avvisi per l'utente.
import { describe, expect, test } from "bun:test"

import { eventText } from "../../src/components/Applications/eventLog"
import { isAnalyzing } from "../../src/components/Profile/documentKind"
import { rangeError } from "../../src/components/Settings/numberInput"
import { formatDateTime } from "../../src/lib/dates"
import { errorText } from "../../src/lib/errorText"
import {
  errorShownRecently,
  markErrorShown,
  NOTICE_WINDOW,
  recentNotice,
} from "../../src/lib/notices"

describe("errori di validazione (422) in italiano", () => {
  const pydantic = {
    response: {
      status: 422,
      data: {
        detail: [
          {
            type: "greater_than_equal",
            loc: ["body", "stale_days"],
            msg: "Input should be greater than or equal to 1",
            input: 0,
            ctx: { ge: 1 },
          },
        ],
      },
    },
  }
  test("niente inglese né JSON grezzo", () => {
    const text = errorText(pydantic)
    expect(text).toContain("almeno 1")
    expect(text).not.toContain("Input should")
    expect(text).not.toContain("{")
  })
  test("i messaggi italiani del server restano, senza «Value error»", () => {
    const detail = [
      { type: "value_error", msg: "Value error, Indirizzo non valido" },
    ]
    expect(errorText({ response: { status: 422, data: { detail } } })).toBe(
      "Indirizzo non valido",
    )
  })
})

describe("limiti dei campi numerici", () => {
  test("sotto il minimo o sopra il massimo: messaggio vicino al campo", () => {
    expect(rangeError(0, 1, undefined)).toBe("Il valore minimo è 1")
    expect(rangeError(150, 0, 100)).toBe("Il valore massimo è 100")
    expect(rangeError(45, 1, undefined)).toBeNull()
    expect(rangeError(null, 1, 100)).toBeNull() // vuoto = predefinito, sempre ammesso
  })
})

describe("orari nell'ora di Roma", () => {
  test("orario del server senza fuso = UTC (inverno e estate)", () => {
    expect(formatDateTime("2026-01-14T13:48:00")).toBe("14/01/2026, 14:48")
    expect(formatDateTime("2026-07-15T12:48:00")).toBe("15/07/2026, 14:48")
    expect(formatDateTime("2026-11-14T09:30:00+00:00")).toBe(
      "14/11/2026, 10:30",
    )
  })
  test("registro della candidatura leggibile", () => {
    expect(eventText("colloquio_fissato", "2026-11-14T09:30:00+00:00")).toBe(
      "Colloquio fissato: 14/11/2026, 10:30",
    )
    expect(eventText("stato_manuale", "colloquio")).toBe(
      "Stato cambiato a mano: Colloquio",
    )
    expect(eventText("risposta_rifiuto", null)).toBe("Risposta: rifiuto")
    expect(eventText("nuovo_tipo_mai_visto", null)).toBe("Nuovo tipo mai visto")
  })
})

describe("documenti", () => {
  test("un CV generato (già analizzato) non resta su «caricato…»", () => {
    expect(
      isAnalyzing({ status: "analizzato", phase: "caricato", progress: 5 }),
    ).toBe(false)
    expect(
      isAnalyzing({
        status: "caricato",
        phase: "lettura del testo",
        progress: 25,
      }),
    ).toBe(true)
  })
})

describe("un solo avviso per errore", () => {
  test("un errore appena mostrato dalla pagina non si ripete", () => {
    markErrorShown(1000)
    expect(errorShownRecently(1000 + NOTICE_WINDOW - 1)).toBe(true)
    expect(errorShownRecently(1000 + NOTICE_WINDOW + 1)).toBe(false)
  })

  test("l'avviso della pagina si ritrova per aggiungergli «Indaga» invece di farne un secondo", () => {
    markErrorShown(2000, {
      id: "pagina-1",
      description: "Servizio non raggiungibile",
    })
    expect(recentNotice(2000 + 10)).toEqual({
      id: "pagina-1",
      description: "Servizio non raggiungibile",
    })
    expect(recentNotice(2000 + NOTICE_WINDOW + 1)).toBeNull()
  })
})
