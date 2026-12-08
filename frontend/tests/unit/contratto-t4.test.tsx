// T4: lettura del contratto nella pagina dell'offerta. Voci con stato, frase citata e fonte; mai «illegale»; il
// consiglio di farlo vedere a un CAF si vede sempre; la conferma nel dubbio arriva dal 409. Dati finti.

import { describe, expect, test } from "bun:test"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { renderToStaticMarkup } from "react-dom/server"

import type { ClauseCheck, ContractReview } from "../../src/client"
import ContractItems from "../../src/components/Offers/ContractItems"
import ContractReviewSection from "../../src/components/Offers/ContractReview"
import {
  consentAsk,
  countLine,
  docsPoll,
  readBlock,
  sortedItems,
} from "../../src/components/Offers/contractRows"
import { K } from "../../src/lib/queryKeys"

const item = (over: Partial<ClauseCheck>): ClauseCheck => ({
  name: "sede",
  label: "Sede di lavoro",
  found: true,
  value: "Borgoliveto",
  quote: "Sede di lavoro: Borgoliveto",
  status: "ok",
  rule: "Trovato nel testo",
  ...over,
})

const review: ContractReview = {
  document_id: "d1",
  document_name: "offerta-finta.pdf",
  analyzed_on: "cloud",
  created_at: "2026-12-07T10:00:00Z",
  advice:
    "Questa lettura non è una consulenza: prima di firmare fallo vedere a un CAF, a un sindacato o a un consulente del lavoro.",
  items: [
    item({}),
    item({
      name: "prova",
      label: "Periodo di prova",
      status: "attenzione",
      value: "8 mesi",
      quote: "Il periodo di prova è di 8 mesi",
      rule: "Prova più lunga di 6 mesi. Il periodo di prova non può superare 6 mesi",
      source: "D.Lgs. 104/2022, art. 7, c. 1",
      url: "https://www.normattiva.it/finto",
    }),
    item({
      name: "preavviso",
      label: "Preavviso",
      found: false,
      status: "manca",
      value: null,
      quote: null,
      rule: "Non trovato nel testo: chiedilo all'azienda",
    }),
  ],
}

describe("voci del contratto", () => {
  test("prima ciò che chiede un'azione, poi ciò che è in regola", () => {
    expect(sortedItems(review.items).map((i) => i.name)).toEqual([
      "prova",
      "preavviso",
      "sede",
    ])
    expect(countLine(review.items)).toBe("1 da guardare · 1 da chiedere")
    expect(countLine([item({})])).toBe("Nessuna voce da guardare")
  })

  test("frase citata, fonte con link, consiglio sempre visibile, mai «illegale»", () => {
    const html = renderToStaticMarkup(<ContractItems review={review} />)
    expect(html).toContain("«Il periodo di prova è di 8 mesi»")
    expect(html).toContain('href="https://www.normattiva.it/finto"')
    expect(html).toContain("D.Lgs. 104/2022, art. 7, c. 1")
    expect(html).toContain("Da chiedere")
    expect(html).toContain("consulente del lavoro")
    expect(html).toContain("dati personali nascosti")
    expect(html.toLowerCase()).not.toContain("illegal")
  })

  test("lettura vuota: nessun errore, solo il consiglio", () => {
    const html = renderToStaticMarkup(
      <ContractItems review={{ ...review, items: [], analyzed_on: null }} />,
    )
    expect(html).toContain("Nessuna voce da guardare")
    expect(html).toContain("CAF")
  })
})

describe("scelta del documento e conferma", () => {
  const doc = { id: "d1", name: "offerta.pdf", ready: true }
  test("il pulsante spento dice perché", () => {
    expect(readBlock(undefined, false)).toContain("Carica")
    expect(readBlock(undefined, true)).toContain("Scegli")
    expect(readBlock({ ...doc, ready: false }, true)).toContain("Sto leggendo")
    expect(
      readBlock({ ...doc, ready: false, note: "Serve la tua conferma." }, true),
    ).toBe(
      "Serve la tua conferma. Puoi risolverlo dall'archivio dei documenti nel Profilo.",
    )
    expect(readBlock(doc, true)).toBeNull()
  })

  test("solo il 409 con «identita» apre la conferma", () => {
    const conflict = (data: object) => ({ response: { status: 409, data } })
    expect(
      consentAsk(conflict({ ask: "identita", provider: "cloud", detail: "D" })),
    ).toEqual({ detail: "D", provider: "cloud", documentId: "" })
    expect(consentAsk(conflict({ detail: "Sto ancora leggendo" }))).toBeNull()
    expect(
      consentAsk({ response: { status: 422, data: { ask: "identita" } } }),
    ).toBeNull()
    expect(consentAsk(new Error("rete"))).toBeNull()
  })
})

describe("rilievi del critico", () => {
  const section = (reading?: null) => {
    const qc = new QueryClient()
    if (reading !== undefined)
      qc.setQueryData([K.offers, "contract", "a1"], reading)
    qc.setQueryData([K.offers, "contract", "a1", "documents"], [])
    qc.setQueryData([K.aiEstimate, "lettore_contratto", 1], {
      text: "circa 1 centesimo",
      available: true,
    })
    return renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <ContractReviewSection appId="a1" />
      </QueryClientProvider>,
    )
  }

  test("finché l'esito carica la scelta non compare (niente sfarfallio)", () => {
    expect(section()).not.toContain("Leggi il contratto")
  })

  test("accanto a «Leggi il contratto» c'è il costo", () => {
    const html = section(null)
    expect(html).toContain("Leggi il contratto")
    expect(html).toContain("circa 1 centesimo")
  })

  test("senza AI il pulsante è spento e dice perché", () => {
    const doc = { id: "d1", name: "offerta.pdf", ready: true }
    expect(readBlock(doc, true, false)).toContain("AI collegata")
    expect(readBlock(doc, true, true)).toBeNull()
  })

  test("documento tagliato: lo si dice", () => {
    const html = renderToStaticMarkup(
      <ContractItems review={{ ...review, truncated: true }} />,
    )
    expect(html).toContain("solo la prima parte")
    expect(
      renderToStaticMarkup(<ContractItems review={review} />),
    ).not.toContain("solo la prima parte")
  })
})

describe("documento caricato e conferma", () => {
  const doc = { id: "d1", name: "offerta.pdf", ready: false }

  test("si rilegge l'elenco finché un documento è in lettura", () => {
    expect(docsPoll([doc])).toBe(1500)
    expect(docsPoll([{ ...doc, ready: true }], 4000)).toBe(4000)
    expect(docsPoll([{ ...doc, note: "Serve la tua conferma" }])).toBe(false)
    expect(docsPoll(undefined)).toBe(false)
  })

  test("la conferma ricorda il documento per cui è stata chiesta", () => {
    const error = {
      response: {
        status: 409,
        data: { ask: "identita", provider: "cloud", detail: "D" },
      },
    }
    expect(consentAsk(error, "d7")?.documentId).toBe("d7")
  })
})
