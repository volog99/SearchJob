// R9d: frase dei motivi di scarto sotto «Lavoro da remoto» (F58) ed eccezione dichiarata di Indeed (F57).
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import type { SourceOut } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let Table: typeof import("../../src/components/Sources/SourcesTable").default
let Confirm: typeof import("../../src/components/Common/ConfirmProvider").ConfirmProvider
let rows: typeof import("../../src/components/Sources/sourceRows")
let client: typeof import("../../src/client/client.gen").client
let adapterBefore: unknown
let baseBefore: string | undefined
const sent: { method?: string; url?: string; data?: unknown }[] = []

beforeAll(async () => {
  registerDom()
  client = (await import("../../src/client/client.gen")).client
  baseBefore = client.getConfig().baseURL
  adapterBefore = client.getConfig().adapter
  client.setConfig({
    baseURL: "http://localhost",
    adapter: async (config: {
      method?: string
      url?: string
      data?: unknown
    }) => {
      sent.push({ method: config.method, url: config.url, data: config.data })
      return { data: [], status: 200, statusText: "OK", headers: {}, config }
    },
  } as never)
  Table = (await import("../../src/components/Sources/SourcesTable")).default
  Confirm = (await import("../../src/components/Common/ConfirmProvider"))
    .ConfirmProvider
  rows = await import("../../src/components/Sources/sourceRows")
})
afterAll(() => {
  client.setConfig({ adapter: adapterBefore } as never)
  client.setConfig({ baseURL: baseBefore })
  unregisterDom()
})

const src = (over: Partial<SourceOut>) =>
  ({
    id: "s1",
    profile_id: "p",
    kind: "remotive",
    name: "Remotive",
    config: {},
    status: "attiva",
    last_error: null,
    last_run_at: null,
    created_at: "2026-12-01T10:00:00",
    key_missing: null,
    ...over,
  }) as SourceOut

const counts = (over: Record<string, unknown> = {}) => ({
  read: 40,
  fit: 9,
  role: 20,
  zone: 8,
  language: 3,
  timezone: 0,
  categories: ["sviluppo software", "analisi dati", "grafica"],
  ...over,
})

describe("frase dei motivi di scarto", () => {
  test("solo i motivi con numero maggiore di zero, con i numeri veri", () => {
    const text = rows.discardsSentence(
      [src({ discards: counts() as never })],
      ["magazziniere"],
    )
    expect(text).toBe(
      "Negli ultimi 7 giorni 40 annunci letti, 9 adatti: 20 lavori (sviluppo software, analisi dati, grafica) lontani dalle tue mansioni di magazziniere, 8 solo per chi vive fuori dall'Europa, 3 scritti in tedesco. Restano accese: poche richieste, e se cambi mansioni non perdi niente.",
    )
    expect(text).not.toContain("fuso")
  })

  test("il fuso compare solo se la fonte lo ha dato", () => {
    const text = rows.discardsSentence(
      [src({ discards: counts({ timezone: 2, role: 0 }) as never })],
      [],
    )
    expect(text).toContain("2 con 6 ore di fuso o più")
    expect(text).not.toContain("lontani dalle tue mansioni")
  })

  test("senza mansione nel profilo la frase non dice «di …»", () => {
    const text = rows.discardsSentence(
      [src({ discards: counts({ categories: [] }) as never })],
      [],
    )
    expect(text).toContain("20 lavori lontani dalle tue mansioni,")
  })

  test("due mansioni si nominano tutte, più di due: «le tue mansioni»", () => {
    const one = [src({ discards: counts({ categories: [] }) as never })]
    expect(rows.discardsSentence(one, ["cuoco", "barista"])).toContain(
      "lontani dalle tue mansioni di cuoco e barista,",
    )
    expect(rows.discardsSentence(one, ["a", "b", "c"])).toContain(
      "lontani dalle tue mansioni,",
    )
  })

  test("nessun annuncio letto o nessun conteggio: frase breve, niente motivi", () => {
    const none = "Negli ultimi 7 giorni nessun annuncio letto."
    expect(rows.discardsSentence([src({})], [])).toBe(none)
    expect(
      rows.discardsSentence(
        [src({ discards: counts({ read: 0, fit: 0 }) as never })],
        [],
      ),
    ).toBe(none)
  })

  test("zero scartati: niente frase dei motivi", () => {
    const text = rows.discardsSentence(
      [
        src({
          discards: counts({
            read: 5,
            fit: 5,
            role: 0,
            zone: 0,
            language: 0,
          }) as never,
        }),
      ],
      [],
    )
    expect(text).toBe("Negli ultimi 7 giorni 5 annunci letti, 5 adatti.")
  })

  test("la tabella la mostra sotto il gruppo, anche a gruppo chiuso", async () => {
    const m = await mountInRouter(
      <Table profileId="p" sources={[src({ discards: counts() as never })]} />,
    )
    const line = m.container.querySelector("[data-testid=scarti-remoti]")
    expect(line?.textContent).toContain("40 annunci letti, 9 adatti")
    m.unmount()
  })
})

describe("eccezione di Indeed", () => {
  const indeed = (over: Partial<SourceOut> = {}) =>
    src({ id: "i1", kind: "jobspy", name: "Indeed Italia", ...over })

  test("accesa con l'eccezione: badge, data, rischio e «Spegni»", async () => {
    const m = await mountInRouter(
      <Table
        profileId="p"
        sources={[
          indeed({
            exception: { accepted_at: "2026-12-05T09:00:00", text_version: 1 },
          }),
        ]}
      />,
    )
    const text = m.container.querySelector("[data-testid=eccezione-fonte]")
    expect(m.container.textContent).toContain("Eccezione")
    expect(text?.textContent).toContain("Contro i termini di Indeed")
    expect(text?.textContent).toContain("rischio di blocco")
    expect(text?.textContent).toContain("Eccezione accettata da te il")
    expect(text?.textContent).not.toContain("permess")
    expect(m.container.textContent).toContain("Spegni")
    m.unmount()
  })

  test("spenta: il rischio resta scritto accanto all'interruttore, senza «Spegni»", async () => {
    const m = await mountInRouter(
      <Table profileId="p" sources={[indeed({ status: "disattiva" })]} />,
    )
    const text = m.container.querySelector("[data-testid=eccezione-fonte]")
    expect(text?.textContent).toContain("Contro i termini di Indeed")
    expect(text?.textContent).toContain("rischio di blocco")
    expect(text?.textContent).not.toContain("Eccezione accettata da te il")
    expect(m.container.textContent).not.toContain("Spegni")
    m.unmount()
  })

  test("la prima accensione non apre finestre: la richiesta porta l'accettazione", async () => {
    sent.length = 0
    const m = await mountInRouter(
      <Confirm>
        <Table profileId="p" sources={[indeed({ status: "disattiva" })]} />
      </Confirm>,
    )
    ;(
      m.container.querySelector(
        '[aria-label="Leggi Indeed Italia"]',
      ) as HTMLElement
    ).click()
    await flush()
    expect(document.querySelector('[role="alertdialog"]')).toBeNull()
    const patch = sent.find((r) => r.method === "patch")
    expect(JSON.parse(String(patch?.data))).toEqual({
      status: "attiva",
      accept_exception: true,
    })
    m.unmount()
  })

  test("già accettata: si riaccende senza chiedere di nuovo", async () => {
    sent.length = 0
    const m = await mountInRouter(
      <Table
        profileId="p"
        sources={[
          indeed({
            status: "disattiva",
            exception: { accepted_at: "2026-12-05T09:00:00", text_version: 1 },
          }),
        ]}
      />,
    )
    ;(
      m.container.querySelector(
        '[aria-label="Leggi Indeed Italia"]',
      ) as HTMLElement
    ).click()
    await flush()
    const patch = sent.find((r) => r.method === "patch")
    expect(JSON.parse(String(patch?.data))).toEqual({ status: "attiva" })
    m.unmount()
  })

  test("«Revoca l'eccezione» la toglie davvero", async () => {
    sent.length = 0
    const m = await mountInRouter(
      <Table
        profileId="p"
        sources={[
          indeed({
            exception: { accepted_at: "2026-12-05T09:00:00", text_version: 1 },
          }),
        ]}
      />,
    )
    const revoke = [...m.container.querySelectorAll("button")].find((b) =>
      b.textContent?.includes("Revoca l'eccezione"),
    ) as HTMLElement
    expect(revoke).toBeDefined()
    revoke.click()
    await flush()
    const patch = sent.find((r) => r.method === "patch")
    expect(JSON.parse(String(patch?.data))).toEqual({
      accept_exception: false,
    })
    m.unmount()
  })
})

describe("robots.txt nella scheda della fonte", () => {
  test("permesso o divieto e Crawl-delay, come informazione", async () => {
    expect(
      rows.robotsText({ host: "esempio.it", allowed: true, crawl_delay: null }),
    ).toBe("robots.txt di esempio.it: consente la lettura automatica")
    const no = rows.robotsText({
      host: "esempio.it",
      allowed: false,
      crawl_delay: 10,
    })
    expect(no).toContain("chiede di non leggere in automatico")
    expect(no).toContain("solo un'informazione")
    expect(no).toContain("10 s tra una richiesta e l'altra")
    const m = await mountInRouter(
      <Table
        profileId="p"
        sources={[
          src({
            kind: "jsonld",
            name: "Ditta",
            robots: { host: "esempio.it", allowed: false, crawl_delay: null },
          }),
        ]}
      />,
    )
    expect(
      m.container.querySelector("[data-testid=robots-fonte]")?.textContent,
    ).toContain("robots.txt di esempio.it")
    m.unmount()
  })
})

describe("ritmo delle richieste", () => {
  test("pausa comune e pause per sito: valori controllati, niente salvataggi a vuoto", async () => {
    const Pace = (await import("../../src/components/Sources/PaceFields"))
      .default
    const saved: unknown[] = []
    const m = await mountInRouter(
      <Pace
        value={2}
        sites={{ "indeed.com": 8 }}
        disabled={false}
        onSave={(body) => saved.push(body)}
      />,
    )
    expect(m.container.textContent).toContain("indeed.com")
    const add = [...m.container.querySelectorAll("button")].find(
      (b) => b.textContent === "Aggiungi",
    ) as HTMLElement
    add.click()
    await flush()
    expect(saved).toHaveLength(0)
    expect(m.container.querySelector("[role=alert]")).not.toBeNull()
    const drop = m.container.querySelector(
      '[aria-label="Togli la pausa di indeed.com"]',
    ) as HTMLElement
    drop.click()
    await flush()
    expect(saved).toEqual([{ site_pace: {} }])
    m.unmount()
  })
})

describe("ritmo: Invio aggiunge il sito", () => {
  test("Invio salva il sito ripulito e svuota i campi", async () => {
    const Pace = (await import("../../src/components/Sources/PaceFields"))
      .default
    const saved: unknown[] = []
    const m = await mountInRouter(
      <Pace
        value={2}
        sites={{}}
        disabled={false}
        onSave={(body) => saved.push(body)}
      />,
    )
    const type = (id: string, text: string) => {
      const input = m.container.querySelector(`#${id}`) as HTMLInputElement
      const setter = Object.getOwnPropertyDescriptor(
        Object.getPrototypeOf(input),
        "value",
      )?.set
      act(() => {
        input.focus()
        setter?.call(input, text)
        input.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true }))
      })
      return input
    }
    const site = type("pausa-sito", "https://www.Indeed.com/jobs")
    const secs = type("pausa-sito-secondi", "7")
    act(() => {
      secs.dispatchEvent(
        new KeyboardEvent("keydown", { key: "Enter", bubbles: true }),
      )
    })
    await flush()
    expect(saved).toEqual([{ site_pace: { "indeed.com": 7 } }])
    expect(site.value).toBe("")
    expect(secs.value).toBe("")
    m.unmount()
  })
})
