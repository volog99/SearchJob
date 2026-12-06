// R7b: attestati completi (F37), segno «inserito a mano» sul campo cambiato (F39), «Dove li metto?» (F37).
import { describe, expect, test } from "bun:test"
import {
  proposalsTitle,
  summarizeProposal,
} from "../../src/components/Profile/proposalText"
import {
  FIELDS,
  manualFieldLabels,
  toFormValues,
  toPayload,
  undoItemPlan,
} from "../../src/components/Profile/sheetFields"

describe("attestato completo (F37)", () => {
  test("il modulo ha durata, esito, numero e scadenza, tutti facoltativi", () => {
    const names = FIELDS.attestati.map((f) => f.name)
    for (const n of ["durata", "esito", "numero", "scadenza"])
      expect(names).toContain(n)
    const values = toFormValues(FIELDS.attestati, {})
    expect(toPayload(FIELDS.attestati, values).durata).toBeNull()
  })

  test("una voce vecchia, senza i campi nuovi, si apre e si salva", () => {
    const old = { nome: "Antincendio", ente: "Ente Finto", data: "2022-03" }
    const payload = toPayload(
      FIELDS.attestati,
      toFormValues(FIELDS.attestati, old),
    )
    expect(payload.nome).toBe("Antincendio")
    expect(payload.numero).toBeNull()
  })

  test("la proposta di un attestato mostra le etichette, le altre restano uguali", () => {
    const text = summarizeProposal("attestati", {
      nome: "Antincendio",
      durata: "4 ore",
      esito: "positivo",
      numero: "FSB-1",
      scadenza: "2027-03",
    })
    expect(text).toBe(
      "Antincendio · durata 4 ore · esito positivo · n. FSB-1 · scade 2027-03",
    )
    expect(
      summarizeProposal("work", { name: "Alfa", position: "Addetto" }),
    ).toBe("Alfa · Addetto")
    expect(summarizeProposal("attestati", {})).toBe("")
  })
})

describe("segno «inserito a mano» (F39)", () => {
  test("elenca solo i campi segnati, con l'etichetta italiana", () => {
    expect(
      manualFieldLabels("attestati", { manual_fields: ["ente", "numero"] }),
    ).toEqual(["Ente", "Numero"])
    expect(manualFieldLabels("attestati", {})).toEqual([])
    expect(
      manualFieldLabels("attestati", { manual_fields: ["inventato"] }),
    ).toEqual([])
  })
})

describe("Dove li metto? (F37)", () => {
  test("un documento generico chiede dove mettere i dati, un CV o un attestato no", () => {
    expect(proposalsTitle({ doc_type: "Busta paga", category: "lavoro" })).toBe(
      "Dove li metto?",
    )
    expect(proposalsTitle({ doc_type: "CV", category: "lavoro" })).toBe(
      "Dati letti",
    )
    expect(
      proposalsTitle({ doc_type: "Attestato HACCP", category: "formazione" }),
    ).toBe("Dati letti")
    expect(proposalsTitle({ doc_type: null, category: null })).toBe(
      "Dati letti",
    )
  })
})

describe("Annulla dopo una modifica di una voce (F17, F39)", () => {
  test("riporta la voce com'era, solo se la scheda è ancora quella appena salvata", () => {
    const original = { nome: "A", source: { document_id: "d1" } }
    const saved = {
      attestati: [
        { nome: "B", source: { manual: true }, manual_fields: ["nome"] },
      ],
    }
    const plan = undoItemPlan("attestati", 0, original, saved)
    expect(plan).toEqual([original])
    // l'elenco ha un'altra lunghezza di quella salvata → la scheda è cambiata: niente ripristino alla cieca
    expect(undoItemPlan("attestati", 3, original, saved)).toBeNull()
    expect(undoItemPlan("attestati", 0, original, {})).toBeNull()
    // la scheda di adesso: se la voce è cambiata dopo il salvataggio non si ripristina alla cieca
    const changed = { attestati: [{ nome: "C", source: { manual: true } }] }
    expect(undoItemPlan("attestati", 0, original, saved, changed)).toBeNull()
    expect(undoItemPlan("attestati", 0, original, saved, saved)).toEqual([
      original,
    ])
    const more = { attestati: [...saved.attestati, { nome: "Nuovo" }] }
    expect(undoItemPlan("attestati", 0, original, saved, more)).toBeNull()
  })
})
