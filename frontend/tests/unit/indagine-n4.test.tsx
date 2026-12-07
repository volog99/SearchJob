// Indagine online su chi assume (spec indagine §8): pulsante, stima, avanzamento, giudizio, fonti, «Incolla il
// testo», eliminazione. Servizio finto: nessuna richiesta vera.
import {
  afterAll,
  afterEach,
  beforeAll,
  describe,
  expect,
  test,
} from "bun:test"
import { act } from "react"
import { toast } from "sonner"

import { type InquiryOut, InquiryService } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let InquiryButton: typeof import("../../src/components/Jobs/InquiryDialog").default

beforeAll(async () => {
  registerDom()
  InquiryButton = (await import("../../src/components/Jobs/InquiryDialog"))
    .default
})
afterAll(unregisterDom)

// i metodi statici di una classe non sono enumerabili: lo spread non li copierebbe
const original = {
  readInquiry: InquiryService.readInquiry,
  startInquiry: InquiryService.startInquiry,
  pasteIntoInquiry: InquiryService.pasteIntoInquiry,
  deleteInquiry: InquiryService.deleteInquiry,
}
let view: Awaited<ReturnType<typeof mountInRouter>> | undefined
afterEach(() => {
  view?.unmount()
  view = undefined
  Object.assign(InquiryService, original)
})

const SUBJECTS = [
  { kind: "azienda" as const, name: "Ditta Finta", included: true },
  { kind: "persona" as const, name: "Persona Inventata", included: false },
]

const inquiry = (extra: Partial<InquiryOut>): InquiryOut => ({
  status: "pronta",
  created_at: "2026-12-03T10:00:00Z",
  updated_at: "2026-12-03T10:00:00Z",
  subjects: SUBJECTS,
  ...extra,
})

const READY = inquiry({
  report: {
    giudizio: [{ frase: "Pagamenti spesso lenti.", fonti: [1] }],
    allarmi: [
      {
        tipo: "stipendi_in_ritardo",
        frase: "Stipendi pagati tardi.",
        fonti: [1],
        isolata: true,
      },
      { tipo: "cause", frase: "Cause in tribunale.", fonti: [1, 2] },
    ],
    sezioni: { dipendenti: [{ frase: "Turni pesanti.", fonti: [2] }] },
    tolte: 2,
  },
  sources: [
    { site: "www.trustpilot.com", status: "letta" },
    {
      site: "www.glassdoor.it",
      status: "bloccata",
      url: "https://www.glassdoor.it/finta",
      detail: "CAPTCHA",
    },
  ],
  evidence: [
    {
      n: 1,
      category: "clienti",
      site: "it.trustpilot.com",
      url: "https://it.trustpilot.com/review/finta",
      excerpt: "Pagano tardi",
      published_at: "2026-03-10",
      match: "certa",
      rating: 2.5,
    },
    {
      n: 2,
      category: "dipendenti",
      site: "www.glassdoor.it",
      excerpt: "Turni lunghi",
      match: "incerta",
    },
  ],
})

type Body = Record<string, unknown>
const asData = <T,>(data: T) => Promise.resolve({ data }) as never

function fake(first: InquiryOut | null, onStart?: (body: Body) => InquiryOut) {
  const started: Body[] = []
  let current = first
  InquiryService.readInquiry = (() => asData(current)) as never
  InquiryService.startInquiry = ((o: { body: Body }) => {
    started.push(o.body)
    current = onStart ? onStart(o.body) : current
    return asData(current)
  }) as never
  return started
}

const text = () => document.body.textContent ?? ""
const button = (name: string) =>
  [...document.body.querySelectorAll("button")].find(
    (b) => b.textContent?.trim() === name,
  )
async function click(name: string) {
  const found = button(name)
  if (!found) throw new Error(`manca il pulsante ${name}`)
  await act(async () => found.click())
  await flush()
  await flush()
}
// happy-dom non dichiara «oninput»: React ascolta allora fuoco e «keyup»
async function write(area: HTMLTextAreaElement | null, value: string) {
  if (!area) throw new Error("manca il campo del testo")
  const set = Object.getOwnPropertyDescriptor(
    window.HTMLTextAreaElement.prototype,
    "value",
  )?.set
  act(() => area.focus())
  await act(async () => {
    set?.call(area, value)
    area.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true }))
  })
}
const SAVED = "Indaga su chi assume1 allarme · 1 isolata · 03/12"
async function open(label = "Indaga su chi assume") {
  view = await mountInRouter(<InquiryButton jobId="j" />)
  await flush()
  await click(label)
}

describe("Indagine su chi assume", () => {
  test("il dettaglio non avvia nulla; il clic chiede la stima e «Avvia» conferma", async () => {
    const started = fake(null, (body) =>
      inquiry({
        status: body.confirmed ? "in_corso" : "in_attesa_conferma",
        estimate: { searches: 14, pages: 9, tokens: 12000 },
        detail: body.confirmed ? "Cerco nei motori (3/14)" : "",
        progress: 20,
      }),
    )
    view = await mountInRouter(<InquiryButton jobId="j" />)
    await flush()
    expect(started).toHaveLength(0)
    await click("Indaga su chi assume")
    expect(started).toEqual([
      { include_person: false, refresh: false, confirmed: false },
    ])
    expect(text()).toContain("14 ricerche")
    expect(text()).toContain("9 pagine")
    const box = document.body.querySelector('[role="checkbox"]')
    expect(box?.getAttribute("aria-checked")).toBe("false") // persona spenta
    await click("Avvia")
    expect(started.at(-1)).toEqual({
      include_person: false,
      refresh: false,
      confirmed: true,
    })
    expect(text()).toContain("Cerco nei motori (3/14)")
  })

  test("accendere la persona in attesa di conferma rifà la stima senza avviare", async () => {
    const started = fake(inquiry({ status: "in_attesa_conferma" }))
    await open()
    const box = document.body.querySelector<HTMLElement>('[role="checkbox"]')
    await act(async () => box?.click())
    await flush()
    expect(started).toEqual([
      { include_person: true, refresh: false, confirmed: false },
    ])
  })

  test("fonte in attesa del capo: avviso evidente", async () => {
    fake(
      inquiry({
        status: "in_corso",
        sources: [{ site: "it.trustpilot.com", status: "attesa_capo" }],
      }),
    )
    await open("Indaga su chi assumeAspetta te")
    expect(
      document.body.querySelector('[role="alert"]')?.textContent,
    ).toContain("Trustpilot chiede un controllo")
  })

  test("pronta: allarmi sul pulsante, giudizio con fonti, frasi tolte, prove", async () => {
    const started = fake(READY)
    await open(SAVED)
    expect(started).toHaveLength(0) // c'è già un'indagine salvata
    expect(text()).toContain("Pagamenti spesso lenti.")
    expect(text()).toContain("segnalazione isolata")
    expect(text()).toContain("2 frasi tolte perché la fonte non le conferma")
    expect(text()).toContain("potrebbe riguardare un omonimo")
    expect(text()).toContain("voto 2,5/5")
    const link = document.body.querySelector(
      'a[href="https://it.trustpilot.com/review/finta"]',
    )
    expect(link?.textContent).toContain("Trustpilot · 03/2026")
    await click("Aggiorna")
    expect(started.at(-1)).toEqual({
      include_person: false,
      refresh: true,
      confirmed: false,
    })
  })

  test("giudizio vuoto dopo la verifica: si dice che online si trova poco", async () => {
    fake(inquiry({ report: {} }))
    await open("Indaga su chi assume03/12")
    expect(text()).toContain("Online si trova poco su questo soggetto")
  })

  test("«Incolla il testo»: errore sulla fonte, poi «Rifai il giudizio»", async () => {
    const started = fake(READY)
    const pasted: Body[] = []
    InquiryService.pasteIntoInquiry = ((o: { body: Body }) => {
      pasted.push(o.body)
      return Promise.reject({
        response: { status: 400, data: { detail: "Prima avvia l'indagine" } },
      })
    }) as never
    await open(SAVED)
    await click("Incolla il testo")
    const area = document.body.querySelector("textarea")
    if (!area) throw new Error("manca il campo del testo")
    await write(area, "Recensione copiata")
    await click("Aggiungi alle prove")
    expect(pasted).toEqual([
      {
        site: "www.glassdoor.it",
        url: "https://www.glassdoor.it/finta",
        text: "Recensione copiata",
        subject: "azienda",
      },
    ])
    expect(text()).toContain("Prima avvia l'indagine")
    expect(document.body.querySelector("textarea")?.value).toBe(
      "Recensione copiata",
    )
    InquiryService.pasteIntoInquiry = (() =>
      asData({ ...READY, stale: true })) as never
    expect(button("Rifai il giudizio")).toBeUndefined()
    await click("Aggiungi alle prove")
    expect(text()).toContain("premi «Rifai il giudizio»")
    await click("Rifai il giudizio")
    expect(started.at(-1)).toEqual({
      include_person: false,
      refresh: false,
      confirmed: false,
    })
  })

  test("annuncio senza chi assume: il messaggio del server, niente da eliminare", async () => {
    const started = fake(null, () =>
      inquiry({
        saved: false,
        status: "errore",
        subjects: [],
        error: "L'annuncio non dice chi assume",
      }),
    )
    await open()
    expect(started).toHaveLength(1)
    expect(text()).toContain("L'annuncio non dice chi assume")
    expect(button("Elimina indagine")).toBeUndefined()
  })

  test("conferma di un giudizio senza ricerche: niente «0 ricerche»", async () => {
    fake(
      inquiry({
        status: "in_attesa_conferma",
        estimate: { searches: 0, pages: 0, tokens: 8000 },
      }),
    )
    await open()
    expect(text()).toContain("nessuna nuova ricerca")
    expect(text()).not.toContain("0 ricerche")
  })

  test("testo incollato già letto dal giudizio: niente «Rifai il giudizio»", async () => {
    fake({
      ...READY,
      sources: [
        { site: "glassdoor.it", status: "letta", detail: "testo incollato" },
      ],
    })
    await open(SAVED)
    expect(button("Rifai il giudizio")).toBeUndefined()
  })

  test("allarmi confermati prima, sopra il giudizio; siti e stati leggibili", async () => {
    fake(READY)
    await open(SAVED)
    const all = text()
    expect(all.indexOf("Cause in tribunale.")).toBeLessThan(
      all.indexOf("Stipendi pagati tardi."),
    )
    expect(all.indexOf("Stipendi pagati tardi.")).toBeLessThan(
      all.indexOf("Pagamenti spesso lenti."),
    )
    expect(all).toContain("Bloccata (CAPTCHA)")
    expect(all).not.toContain("data non indicata")
    expect(all).toContain("Spento di serie")
  })

  test("a finestra chiusa il controllo da risolvere si vede e si annuncia", async () => {
    const warned: string[] = []
    const warning = toast.warning
    toast.warning = ((message: string) => warned.push(message)) as never
    fake(
      inquiry({
        status: "in_corso",
        sources: [{ site: "it.trustpilot.com", status: "attesa_capo" }],
      }),
    )
    view = await mountInRouter(<InquiryButton jobId="j" />)
    await flush()
    await flush()
    expect(text()).toContain("Aspetta te")
    expect(warned).toHaveLength(1)
    expect(warned[0]).toContain("Trustpilot")
    await click("Indaga su chi assumeAspetta te")
    expect(
      document.body.querySelector('[role="alert"]')?.textContent,
    ).toContain("3 minuti")
    toast.warning = warning
  })

  test("stesso sito due volte: il modulo si apre solo sulla fonte scelta", async () => {
    fake({
      ...READY,
      sources: [
        { site: "glassdoor.it", status: "bloccata", url: "https://a.finta.it" },
        { site: "glassdoor.it", status: "bloccata", url: "https://b.finta.it" },
      ],
    })
    await open(SAVED)
    await click("Incolla il testo")
    expect(document.body.querySelectorAll("textarea")).toHaveLength(1)
  })

  test("testo troppo lungo: si taglia a 4000 e lo si dice", async () => {
    fake(READY)
    await open(SAVED)
    await click("Incolla il testo")
    expect(text()).toContain("0 / 4000 caratteri")
    await write(document.body.querySelector("textarea"), "a".repeat(4100))
    expect(document.body.querySelector("textarea")?.value).toHaveLength(4000)
    expect(text()).toContain("4000 / 4000 caratteri")
    expect(text()).toContain("ho tenuto solo i primi 4000")
  })

  test("un indirizzo «javascript:» non diventa mai un link", async () => {
    const bad = "javascript:alert(1)"
    fake({
      ...READY,
      sources: [{ site: "glassdoor.it", status: "bloccata", url: bad }],
      evidence: READY.evidence?.map((e) => ({ ...e, url: bad })),
    })
    await open(SAVED)
    expect(text()).toContain("Pagamenti spesso lenti.")
    expect(document.body.querySelectorAll("a[href]")).toHaveLength(0)
  })

  test("clic prima che la lettura finisca: parte una volta sola", async () => {
    const started = fake(null, () => inquiry({ status: "in_corso" }))
    let answer: () => void = () => {}
    InquiryService.readInquiry = (() =>
      new Promise((resolve) => {
        answer = () => resolve({ data: null } as never)
      })) as never
    view = await mountInRouter(<InquiryButton jobId="j" />)
    await click("Indaga su chi assume")
    expect(text()).toContain("Carico…")
    expect(started).toHaveLength(0)
    await act(async () => answer())
    await flush()
    await flush()
    expect(started).toHaveLength(1)
  })

  test("mentre il server avvia si legge «Avvio…»", async () => {
    fake(null)
    InquiryService.startInquiry = (() => new Promise(() => {})) as never
    await open()
    expect(text()).toContain("Avvio…")
  })

  test("«Elimina indagine» chiede conferma e poi chiude", async () => {
    fake(READY)
    let deleted = 0
    InquiryService.deleteInquiry = (() => {
      deleted += 1
      InquiryService.readInquiry = (() => asData(null)) as never
      return asData({ message: "Indagine eliminata" })
    }) as never
    await open(SAVED)
    await click("Elimina indagine")
    expect(deleted).toBe(0)
    await click("Sì, elimina")
    expect(deleted).toBe(1)
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    expect(button("Indaga su chi assume")).toBeTruthy()
  })
})
