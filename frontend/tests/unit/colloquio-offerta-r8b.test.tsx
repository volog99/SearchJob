// R8b: pagina del colloquio (tipo, esito, note, profilo vuoto) e pagina dell'offerta (mercato, risposta con email
// da aprire, nessun invio da SearchJob). Servizi finti: nessuna richiesta vera. Dati finti.
import {
  afterAll,
  afterEach,
  beforeAll,
  describe,
  expect,
  test,
} from "bun:test"
import { act } from "react"

import {
  AiService,
  type ApplicationOut,
  ApplicationsService,
  OffersService,
} from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let InterviewPage: typeof import("../../src/components/Applications/InterviewPage").default
let OfferPage: typeof import("../../src/components/Offers/OfferPage").default

beforeAll(async () => {
  registerDom()
  InterviewPage = (
    await import("../../src/components/Applications/InterviewPage")
  ).default
  OfferPage = (await import("../../src/components/Offers/OfferPage")).default
})
afterAll(unregisterDom)

const original = {
  setInterviewDetails: ApplicationsService.setInterviewDetails,
  readInterviewPrep: ApplicationsService.readInterviewPrep,
  listDebriefs: undefined as unknown,
  compareOffers: OffersService.compareOffers,
  offerMarket: OffersService.offerMarket,
  updateOffer: OffersService.updateOffer,
  offerContacts: OffersService.offerContacts,
  readEstimate: AiService.readEstimate,
}
afterEach(() => {
  Object.assign(AiService, { readEstimate: original.readEstimate })
  Object.assign(OffersService, {
    updateOffer: original.updateOffer,
    offerContacts: original.offerContacts,
  })
  Object.assign(ApplicationsService, {
    setInterviewDetails: original.setInterviewDetails,
    readInterviewPrep: original.readInterviewPrep,
  })
  Object.assign(OffersService, {
    compareOffers: original.compareOffers,
    offerMarket: original.offerMarket,
  })
  document.body.innerHTML = ""
})

const asData = <T,>(data: T) => Promise.resolve({ data }) as never
const APP = {
  id: "a1",
  job_id: "j1",
  title: "Mulettista finto",
  company: "Coop Finta",
  location: "Anzola",
  recipient: "hr@coop-finta.example",
  channel: "email",
  status: "colloquio",
  reason: null,
  sent_at: "2026-11-20T10:00:00Z",
  attachments: ["CV_finto.pdf"],
  interview_at: "2026-12-10T08:30:00Z",
  interview_location: "Sede di Anzola",
  interview_kind: null,
  interview_kind_why: null,
  interview_outcome: null,
  interview_notes: null,
} as unknown as ApplicationOut

const radio = (root: ParentNode, name: string) =>
  [...root.querySelectorAll<HTMLElement>("[role=radio]")].find(
    (b) => b.textContent?.trim() === name,
  )

describe("Colloquio", () => {
  test("titolo, data e azioni; il tipo si salva con la scelta e il motivo", async () => {
    const saved: unknown[] = []
    ApplicationsService.readInterviewPrep = (() => asData(null)) as never
    ApplicationsService.setInterviewDetails = ((o: { body: unknown }) => {
      saved.push(o.body)
      return asData(APP)
    }) as never
    const m = await mountInRouter(<InterviewPage app={APP} profileId="p" />)
    await flush()
    expect(m.container.querySelector("h1")?.textContent).toBe(
      "Colloquio con Coop Finta",
    )
    expect(m.container.querySelector("header p")?.textContent).toContain(
      "Sede di Anzola · Mulettista finto · candidatura del 20/11/2026",
    )
    const text = m.container.textContent ?? ""
    for (const part of [
      "Aggiungi al calendario",
      "Copia dell'annuncio",
      "Con le risorse umane",
      "Tecnico o pratico",
      "In inglese",
      "Di gruppo",
      "Domande probabili",
      "Dopo: com'è andata?",
      "Chi chiama",
      "A portata di mano",
    ])
      expect(text).toContain(part)
    act(() => radio(m.container, "Tecnico o pratico")?.click())
    await flush()
    expect(saved[0]).toMatchObject({ kind: "tecnico" })
    m.unmount()
  })

  test("«Scelto da me: …» mostra la scelta salvata e il suo motivo", async () => {
    ApplicationsService.readInterviewPrep = (() => asData(null)) as never
    const m = await mountInRouter(
      <InterviewPage
        app={{
          ...APP,
          interview_kind: "tecnico",
          interview_kind_why: "il ruolo chiede il patentino",
        }}
        profileId="p"
      />,
    )
    await flush()
    expect(m.container.textContent).not.toContain("Scelto da me")
    const why = m.container.querySelector<HTMLInputElement>("#motivo-tipo")
    expect(why?.value).toBe("il ruolo chiede il patentino")
    expect(why?.className).toContain("w-full")
    expect(
      m.container.querySelector('label[for="motivo-tipo"]')?.className,
    ).not.toContain("sr-only")
    expect(
      radio(m.container, "Tecnico o pratico")?.getAttribute("aria-checked"),
    ).toBe("true")
    m.unmount()
  })

  test("esito e note: «Salva nella candidatura» manda tutto, il resto resta com'era", async () => {
    const saved: Record<string, unknown>[] = []
    ApplicationsService.readInterviewPrep = (() => asData(null)) as never
    ApplicationsService.setInterviewDetails = ((o: {
      body: Record<string, unknown>
    }) => {
      saved.push(o.body)
      return asData(APP)
    }) as never
    const m = await mountInRouter(
      <InterviewPage
        app={{ ...APP, interview_kind: "gruppo" }}
        profileId="p"
      />,
    )
    await flush()
    act(() => radio(m.container, "Bene")?.click())
    await flush()
    expect(saved[0]).toMatchObject({ kind: "gruppo", outcome: "bene" })
    const area =
      m.container.querySelector<HTMLTextAreaElement>("#note-colloquio")
    const setter = Object.getOwnPropertyDescriptor(
      HTMLTextAreaElement.prototype,
      "value",
    )?.set
    act(() => area?.focus())
    act(() => {
      setter?.call(area, "Domande sul carrello")
      area?.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true }))
    })
    await flush()
    const save = [...m.container.querySelectorAll("button")].find(
      (b) => b.textContent === "Salva nella candidatura",
    )
    act(() => save?.click())
    await flush()
    expect(saved[1]).toMatchObject({ notes: "Domande sul carrello" })
    m.unmount()
  })

  test("senza data, senza allegati e senza preparazione non si rompe nulla", async () => {
    ApplicationsService.readInterviewPrep = (() => asData(null)) as never
    const m = await mountInRouter(
      <InterviewPage
        app={{
          ...APP,
          interview_at: null,
          interview_location: null,
          attachments: [],
          company: null,
          recipient: null,
          sent_at: null,
        }}
        profileId="p"
      />,
    )
    await flush()
    expect(m.container.querySelector("h1")?.textContent).toBe(
      "Colloquio con l'azienda",
    )
    const cal = [...m.container.querySelectorAll("button")].find((b) =>
      b.textContent?.includes("Aggiungi al calendario"),
    )
    expect(cal?.disabled).toBe(true)
    expect(m.container.textContent).toContain(
      "Il colloquio non ha ancora una data",
    )
    expect(m.container.textContent).toContain("Nessun contatto indicato")
    m.unmount()
  })
})

const OFFER = { ...APP, status: "offerta" } as ApplicationOut
const COLUMN = {
  application_id: "a1",
  company: "Coop Finta",
  title: "Mulettista finto",
  details: { ral: 21000, benefit: [] },
  net_month: 1400,
  ccnl: "CCNL Logistica",
  ccnl_status: null,
  commute: null,
}

describe("Offerta", () => {
  test("«non indicato» dove la fonte tace; con pochi annunci il mercato dice che non bastano", async () => {
    OffersService.compareOffers = (() =>
      asData({ columns: [COLUMN], best: {} })) as never
    OffersService.offerMarket = (() =>
      asData({
        count: 2,
        days: 60,
        radius_km: 30,
        enough: false,
        low: null,
        high: null,
        median: null,
        offer_net: 1400,
        position: null,
        note: "",
      })) as never
    const m = await mountInRouter(
      <OfferPage app={OFFER} others={[]} profileId="p" />,
    )
    await flush()
    expect(m.container.querySelector("h1")?.textContent).toBe(
      "Offerta di Coop Finta",
    )
    expect(m.container.textContent).toContain("Non indicati nell'annuncio")
    expect(m.container.textContent).toContain("Aggiungi i dati dell'offerta")
    expect(m.container.textContent).toContain(
      "non bastano per un confronto serio",
    )
    expect(m.container.textContent).not.toContain("circa 1400 €")
    const select =
      m.container.querySelector<HTMLSelectElement>("#confronta-con")
    expect(select?.disabled).toBe(true) // nessun'altra offerta
    m.unmount()
  })

  test("la risposta si prepara e si apre come email: nessun invio da SearchJob", async () => {
    OffersService.compareOffers = (() =>
      asData({ columns: [COLUMN], best: {} })) as never
    OffersService.offerMarket = (() =>
      asData({
        count: 6,
        days: 60,
        radius_km: 30,
        enough: true,
        low: 1300,
        high: 1700,
        median: 1500,
        offer_net: 1400,
        position: "sotto",
        note: "",
      })) as never
    const m = await mountInRouter(
      <OfferPage app={OFFER} others={[]} profileId="p" />,
    )
    await flush()
    expect(m.container.textContent).toContain("Scegli una risposta")
    expect(m.container.textContent).toContain("sotto la metà degli annunci")
    expect(m.container.textContent).toContain("Nessun benefit scritto")
    act(() => radio(m.container, "Vorrei trattare")?.click())
    await flush()
    const link = [...m.container.querySelectorAll("a")].find(
      (a) => a.textContent === "Apri l'email pronta",
    )
    const href = link?.getAttribute("href") ?? ""
    expect(href.startsWith("mailto:hr%40coop-finta.example?subject=")).toBe(
      true,
    )
    expect(decodeURIComponent(href)).toContain("Nessun benefit scritto")
    expect(
      [...m.container.querySelectorAll("button")].some((b) =>
        /invia(?!re)/i.test(b.textContent ?? ""),
      ),
    ).toBe(false) // nessun pulsante che invii dall'app
    m.unmount()
  })

  test("senza dati l'offerta non si rompe: nessun punto, nessun destinatario", async () => {
    OffersService.compareOffers = (() =>
      asData({
        columns: [{ ...COLUMN, details: {}, net_month: null }],
        best: {},
      })) as never
    OffersService.offerMarket = (() =>
      asData({
        count: 0,
        days: 60,
        radius_km: 30,
        enough: false,
        offer_net: null,
        note: "",
      })) as never
    const m = await mountInRouter(
      <OfferPage
        app={{ ...OFFER, recipient: null, location: null, company: null }}
        others={[]}
        profileId="p"
      />,
    )
    await flush()
    expect(m.container.querySelector("h1")?.textContent).toBe(
      "Offerta di azienda",
    )
    expect(m.container.textContent).toContain("Non ho ancora annunci simili")
    m.unmount()
  })
})

const estimate = (available: boolean) =>
  (() =>
    asData({
      eur: 0,
      available,
      text: available ? "gratis, sul PC" : "AI non collegata",
    })) as never

async function typeInto(el: Element | null, value: string) {
  const setter = Object.getOwnPropertyDescriptor(
    HTMLInputElement.prototype,
    "value",
  )?.set
  act(() => (el as HTMLElement).focus())
  act(() => {
    setter?.call(el, value)
    el?.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true }))
  })
  await flush()
}

const buttons = (root: ParentNode, name: string) =>
  [...root.querySelectorAll("button")].filter(
    (b) => b.textContent?.trim() === name,
  )

describe("Colloquio, correzioni di Carlo", () => {
  test("«Simula 10 minuti» sta in testata; senza AI i riquadri dicono come collegarla, non hanno «Prepara»", async () => {
    ApplicationsService.readInterviewPrep = (() => asData(null)) as never
    AiService.readEstimate = estimate(false)
    const m = await mountInRouter(<InterviewPage app={APP} profileId="p" />)
    await flush()
    const header = m.container.querySelector("header")
    expect(buttons(header as ParentNode, "Simula 10 minuti")).toHaveLength(1)
    expect(buttons(m.container, "Prepara")).toHaveLength(0)
    const hints = m.container.querySelectorAll("[data-testid=senza-ai]")
    expect(hints.length).toBe(3) // domande, «Da chiarire», «Domande da fare tu»
    const link = hints[0]?.querySelector("a")
    expect(link?.getAttribute("href")).toBe("/settings/ai")
    m.unmount()
  })

  test("con l'AI «Da chiarire» e «Domande da fare tu» hanno «Prepara»; la preparazione parte", async () => {
    const asked: string[] = []
    ApplicationsService.readInterviewPrep = (() => asData(null)) as never
    ApplicationsService.requestInterviewPrep = (() => {
      asked.push("prep")
      return Promise.reject(new Error("finto"))
    }) as never
    AiService.readEstimate = estimate(true)
    const m = await mountInRouter(<InterviewPage app={APP} profileId="p" />)
    await flush()
    const all = buttons(m.container, "Prepara")
    expect(all).toHaveLength(3)
    act(() => all[2]?.click())
    await flush()
    expect(asked).toEqual(["prep"])
    m.unmount()
  })

  test("«Chi chiama» mostra il nome con email e telefono come collegamenti", async () => {
    ApplicationsService.readInterviewPrep = (() => asData(null)) as never
    OffersService.offerContacts = (() =>
      asData([
        {
          id: "c1",
          name: "Laura Finta",
          email: "laura@coop-finta.example",
          phone: "+393331112222",
        },
      ])) as never
    const m = await mountInRouter(<InterviewPage app={APP} profileId="p" />)
    await flush()
    expect(m.container.textContent).toContain("Laura Finta")
    const hrefs = [...m.container.querySelectorAll("a")].map((a) =>
      a.getAttribute("href"),
    )
    expect(hrefs).toContain("mailto:laura@coop-finta.example")
    expect(hrefs).toContain("tel:+393331112222")
    m.unmount()
  })
})

const OTHER_OFFER = {
  id: "a2",
  company: "Logistica Seconda",
  title: "Magazziniere",
} as ApplicationOut

describe("Offerta, correzioni di Carlo", () => {
  test("la RAL si scrive nel campo e si salva sull'offerta", async () => {
    const saved: unknown[] = []
    OffersService.compareOffers = (() =>
      asData({ columns: [COLUMN], best: {} })) as never
    OffersService.offerMarket = (() =>
      asData({
        count: 0,
        days: 60,
        radius_km: 30,
        enough: false,
        offer_net: null,
        note: "",
      })) as never
    OffersService.updateOffer = ((o: { body: unknown }) => {
      saved.push(o.body)
      return asData({})
    }) as never
    const m = await mountInRouter(
      <OfferPage app={OFFER} others={[]} profileId="p" />,
    )
    await flush()
    const input = m.container.querySelector<HTMLInputElement>("#ral-offerta")
    expect(input?.value).toBe("21000")
    await typeInto(input, "24.000")
    const save = buttons(m.container, "Salva la RAL")[0]
    expect(save?.disabled).toBe(false)
    act(() => save?.click())
    await flush()
    expect(saved).toEqual([{ ral: 24000 }])
    await typeInto(input, "venti")
    expect(buttons(m.container, "Salva la RAL")[0]?.disabled).toBe(true)
    expect(m.container.textContent).toContain("Numero non valido")
    m.unmount()
  })

  test("due offerte su tre colonne, la migliore evidenziata, le voci vuote raggruppate", async () => {
    const second = {
      ...COLUMN,
      application_id: "a2",
      company: "Logistica Seconda",
      details: {
        ral: 24000,
        benefit: [{ nome: "Buoni pasto", valore_mese: 8 }],
      },
      net_month: 1550,
    }
    OffersService.compareOffers = (() =>
      asData({
        columns: [COLUMN, second],
        best: { ral: "a2", net_month: "a2" },
      })) as never
    OffersService.offerMarket = (() =>
      asData({
        count: 0,
        days: 60,
        radius_km: 30,
        enough: false,
        note: "",
      })) as never
    const m = await mountInRouter(
      <OfferPage app={OFFER} others={[OTHER_OFFER]} profileId="p" />,
    )
    await flush()
    const heads = [...m.container.querySelectorAll("thead th")].map(
      (h) => h.textContent,
    )
    expect(heads).toHaveLength(3)
    expect(heads[1]).toContain("Coop Finta")
    expect(heads[2]).toBe("Logistica Seconda")
    const best = [...m.container.querySelectorAll("[data-best]")]
    expect(best.map((b) => b.textContent).join(" ")).toContain("24.000")
    expect(best.length).toBeGreaterThanOrEqual(2)
    const select =
      m.container.querySelector<HTMLSelectElement>("#confronta-con")
    expect(select?.disabled).toBe(false)
    expect(m.container.textContent).toContain("Non indicati nell'annuncio")
    m.unmount()
  })

  test("«Modifica i dati dell'offerta» apre il modulo con la RAL", async () => {
    OffersService.compareOffers = (() =>
      asData({ columns: [COLUMN], best: {} })) as never
    OffersService.offerMarket = (() =>
      asData({
        count: 0,
        days: 60,
        radius_km: 30,
        enough: false,
        note: "",
      })) as never
    const m = await mountInRouter(
      <OfferPage app={OFFER} others={[]} profileId="p" />,
    )
    await flush()
    act(() => buttons(m.container, "Modifica i dati dell'offerta")[0]?.click())
    await flush()
    expect(m.container.querySelector("#offerta-a1-ral")).not.toBeNull()
    m.unmount()
  })
})
