// Scheda «Concorsi» (spec funzioni prima del collaudo §2.8, T9): esito in parole, requisiti con il segno, filtri
// mandati al server, «Segui» spento con il motivo finché manca la valutazione, errore sulla sua riga. Servizi finti.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import {
  AiService,
  CalendarService,
  ConcorsiService,
  type ConcorsoRow,
  JobsService,
} from "../../src/client"
import {
  deadlineInfo,
  displayTitle,
  outcomeBadge,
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
  readEstimate: AiService.readEstimate,
  deadlineDownload: CalendarService.deadlineDownload,
}
const asData = <T,>(data: T) => Promise.resolve({ data }) as never
const estimate = (available: boolean) =>
  (() =>
    asData({
      eur: 0,
      available,
      text: available ? "gratis, sul PC" : "AI non collegata",
    })) as never

describe("testi dei concorsi", () => {
  test("requisiti ed esito in parole semplici, mai due «:»", () => {
    expect(requirementText(ROWS[0].requisiti[0])).toBe("Età massima 35 anni")
    expect(requirementText(ROWS[0].requisiti[1])).toBe(
      "Cittadinanza italiana o dell'Unione europea",
    )
    const albo = row({
      esito: "missing",
      requisiti: [
        {
          tipo: "albo",
          valore: "Ordine degli Ingegneri",
          stato: "missing",
          fonte: "pagina",
        },
      ],
    })
    expect(outcomeDetail(albo)).toBe(
      "Manca l'iscrizione all'Ordine degli Ingegneri",
    )
    for (const r of [ROWS[0], albo])
      expect(outcomeDetail(r).split(":").length).toBeLessThanOrEqual(2)
    expect(outcomeDetail(ROWS[1])).toBe(
      "Testo letto, nessun requisito riconosciuto: leggili con l'AI o carica il PDF",
    )
    expect(outcomeDetail(row({}))).toContain("carica il PDF del bando")
    expect(outcomeDetail(row({ pdf: true }))).toContain("leggili sul bando")
  })

  test("«Non verificabile» diviso: serve il PDF o da leggere con l'AI", () => {
    expect(outcomeBadge(row({})).label).toBe("Serve il PDF")
    expect(outcomeBadge(ROWS[1]).label).toBe("Da leggere con l'AI")
    const some = row({
      requisiti: [
        { tipo: "eta", valore: "35", stato: "unknown", fonte: "pagina" },
      ],
    })
    expect(outcomeBadge(some).label).toBe("Non verificabile")
  })

  test("titolo del bando, mai l'identificativo", () => {
    expect(displayTitle(row({ titolo: "Bando inPA 7f3a9c21" }))).toEqual({
      text: "Bando senza titolo · inPA",
      tooltip: "Identificativo: 7f3a9c21",
    })
    expect(displayTitle(row({ titolo: null, fonte: "gu_concorsi" })).text).toBe(
      "Bando senza titolo · Gazzetta Ufficiale",
    )
    expect(displayTitle(ROWS[0]).text).toBe("Concorso per tecnici finti")
  })

  test("«scade tra N giorni»: gialla fino a 7, rossa fino a 2", () => {
    const today = "2026-12-07"
    expect(deadlineInfo("2026-12-09", today)).toEqual({
      text: "scade tra 2 giorni",
      tone: "destructive",
    })
    expect(deadlineInfo("2026-12-14", today)).toEqual({
      text: "scade tra 7 giorni",
      tone: "warning",
    })
    expect(deadlineInfo("2026-12-07", today).text).toBe("scade oggi")
    expect(deadlineInfo("2026-12-20", today).tone).toBeNull()
    expect(deadlineInfo(null, today).text).toBe("scadenza non indicata")
  })
})

describe("scheda Concorsi", () => {
  test("filtri al server, Segui spento con il motivo, errore sulla sua riga", async () => {
    const asked: unknown[] = []
    ConcorsiService.listConcorsi = ((opts: { query: unknown }) => {
      asked.push(opts.query)
      return asData(ROWS)
    }) as never
    AiService.readEstimate = estimate(true)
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
    expect(second.querySelector(`[id="${hint}"]`)?.textContent).toBe(
      "Potrai seguirlo dopo la prossima ricerca, quando sarà valutato.",
    )
    const ai = [...second.querySelectorAll("button")].find(
      (b) => b.textContent === "Leggi i requisiti con l'AI",
    ) as HTMLButtonElement
    await act(async () => ai.click())
    await flush()
    expect(document.body.textContent).toContain("Costo stimato: gratis, sul PC")
    const cancel = [...document.body.querySelectorAll("button")].find(
      (b) => b.textContent === "Annulla",
    ) as HTMLButtonElement
    await act(async () => cancel.click())
    await flush()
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
    restore()
  })

  test("senza AI collegata: lettura con l'AI spenta e Segui dice di collegarla", async () => {
    ConcorsiService.listConcorsi = (() => asData(ROWS)) as never
    AiService.readEstimate = estimate(false)
    const view = await mountInRouter(
      <ConfirmProvider>
        <Concorsi profileId="p" />
      </ConfirmProvider>,
    )
    await flush()
    const second = view.container.querySelector(
      '[data-testid="concorso-j2"]',
    ) as HTMLElement
    const ai = [...second.querySelectorAll("button")].find(
      (b) => b.textContent === "Leggi i requisiti con l'AI",
    ) as HTMLButtonElement
    expect(ai.disabled).toBe(true)
    const aiHint = ai.getAttribute("aria-describedby") ?? ""
    expect(second.querySelector(`[id="${aiHint}"]`)?.textContent).toContain(
      "collega prima un'AI",
    )
    expect(second.textContent).toContain("prima collega un'AI")
    view.unmount()
    restore()
  })

  test("«Aggiungi al calendario» solo con la scadenza, errore sulla sua riga", async () => {
    ConcorsiService.listConcorsi = (() =>
      asData([...ROWS, row({ job_id: "j3", scadenza: null })])) as never
    AiService.readEstimate = estimate(true)
    const asked: unknown[] = []
    CalendarService.deadlineDownload = ((opts: { path: unknown }) => {
      asked.push(opts.path)
      return Promise.reject({
        response: {
          status: 422,
          data: { detail: "L'annuncio non ha una scadenza scritta" },
        },
      })
    }) as never
    const view = await mountInRouter(
      <ConfirmProvider>
        <Concorsi profileId="p" />
      </ConfirmProvider>,
    )
    await flush()
    const card = (id: string) =>
      view.container.querySelector(
        `[data-testid="concorso-${id}"]`,
      ) as HTMLElement
    const addButton = (id: string) =>
      [...card(id).querySelectorAll("button")].find(
        (b) => b.textContent === "Aggiungi al calendario",
      )
    expect(addButton("j3")).toBeUndefined() // senza scadenza non c'è nulla da aggiungere
    await act(async () => addButton("j1")?.click())
    await flush()
    expect(asked).toEqual([{ profile_id: "p", job_id: "j1" }])
    expect(card("j1").querySelector('[role="alert"]')?.textContent).toContain(
      "non ha una scadenza",
    )
    expect(card("j2").querySelector('[role="alert"]')).toBeNull()
    view.unmount()
    restore()
  })
})

function restore() {
  Object.assign(CalendarService, {
    deadlineDownload: original.deadlineDownload,
  })
  Object.assign(ConcorsiService, { listConcorsi: original.listConcorsi })
  Object.assign(JobsService, { setJobStatus: original.setJobStatus })
  Object.assign(AiService, { readEstimate: original.readEstimate })
}
