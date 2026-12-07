// Scheda «Concorsi» (spec funzioni prima del collaudo §2.8, T9): esito in parole, requisiti con il segno, filtri
// mandati al server, «Segui» spento con il motivo finché manca la valutazione, errore sulla sua riga. Servizi finti.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import {
  ConcorsiService,
  type ConcorsoRow,
  JobsService,
} from "../../src/client"
import {
  outcomeDetail,
  requirementText,
} from "../../src/components/Jobs/concorsiText"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let Concorsi: typeof import("../../src/components/Jobs/Concorsi").default
let ConfirmProvider: typeof import("../../src/components/Common/ConfirmProvider").ConfirmProvider

beforeAll(async () => {
  registerDom()
  Concorsi = (await import("../../src/components/Jobs/Concorsi")).default
  ConfirmProvider = (
    await import("../../src/components/Common/ConfirmProvider")
  ).ConfirmProvider
})
afterAll(unregisterDom)

const row = (over: Partial<ConcorsoRow>): ConcorsoRow => ({
  job_id: "j1",
  ente: "Comune Finto",
  titolo: "Concorso per tecnici finti",
  scadenza: "2026-12-20",
  url: "https://example.invalid/bando",
  fonte: "inpa",
  requisiti: [],
  esito: "unknown",
  seguito: false,
  valutato: true,
  pdf: false,
  ai_letto: false,
  ai_possibile: false,
  ...over,
})
const ROWS: ConcorsoRow[] = [
  row({
    job_id: "j1",
    esito: "missing",
    requisiti: [
      { tipo: "eta", valore: "35", stato: "missing", fonte: "pagina" },
      { tipo: "cittadinanza", valore: "UE", stato: "ok", fonte: "pagina" },
    ],
  }),
  row({
    job_id: "j2",
    titolo: "Selezione per periti finti",
    valutato: false,
    ai_possibile: true,
  }),
]
const original = {
  listConcorsi: ConcorsiService.listConcorsi,
  setJobStatus: JobsService.setJobStatus,
}
const asData = <T,>(data: T) => Promise.resolve({ data }) as never

describe("testi dei concorsi", () => {
  test("requisiti ed esito in parole semplici", () => {
    expect(requirementText(ROWS[0].requisiti[0])).toBe("Età massima 35 anni")
    expect(requirementText(ROWS[0].requisiti[1])).toBe(
      "Cittadinanza italiana o dell'Unione europea",
    )
    expect(outcomeDetail(ROWS[0])).toBe("Manca: Età massima 35 anni")
    expect(outcomeDetail(ROWS[1])).toContain("carica il PDF del bando")
    expect(outcomeDetail(row({ pdf: true }))).toContain("leggili sul bando")
  })
})

describe("scheda Concorsi", () => {
  test("filtri al server, Segui spento con il motivo, errore sulla sua riga", async () => {
    const asked: unknown[] = []
    ConcorsiService.listConcorsi = ((opts: { query: unknown }) => {
      asked.push(opts.query)
      return asData(ROWS)
    }) as never
    JobsService.setJobStatus = (() =>
      Promise.reject({
        response: { status: 404, data: { detail: "Annuncio non trovato" } },
      })) as never
    const view = await mountInRouter(
      <ConfirmProvider>
        <Concorsi profileId="p" />
      </ConfirmProvider>,
    )
    const first = view.container.querySelector(
      '[data-testid="concorso-j1"]',
    ) as HTMLElement
    const second = view.container.querySelector(
      '[data-testid="concorso-j2"]',
    ) as HTMLElement
    expect(first.textContent).toContain("Manca un requisito")
    expect(first.textContent).toContain("✗ Età massima 35 anni")
    expect(first.textContent).not.toContain("Leggi i requisiti con l'AI")
    expect(second.textContent).toContain("Leggi i requisiti con l'AI")
    const follow2 = [...second.querySelectorAll("button")].find(
      (b) => b.textContent === "Segui",
    ) as HTMLButtonElement
    expect(follow2.disabled).toBe(true)
    const hint = follow2.getAttribute("aria-describedby") ?? ""
    expect(second.querySelector(`[id="${hint}"]`)?.textContent).toContain(
      "valutazione",
    )
    const follow1 = [...first.querySelectorAll("button")].find(
      (b) => b.textContent === "Segui",
    ) as HTMLButtonElement
    await act(async () => follow1.click())
    await flush()
    expect(first.querySelector('[role="alert"]')?.textContent).toContain(
      "Annuncio non trovato",
    )
    expect(second.querySelector('[role="alert"]')).toBeNull()
    const esito = view.container.querySelector(
      'select[aria-label="Esito"]',
    ) as HTMLSelectElement
    await act(async () => {
      esito.value = "ok"
      esito.dispatchEvent(new Event("change", { bubbles: true }))
    })
    await flush()
    expect(asked.at(-1)).toEqual({ scadenza: "aperte", esito: "ok" })
    expect(asked[0]).toEqual({ scadenza: "aperte", esito: undefined })
    view.unmount()
    Object.assign(ConcorsiService, { listConcorsi: original.listConcorsi })
    Object.assign(JobsService, { setJobStatus: original.setJobStatus })
  })
})
