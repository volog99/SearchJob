// Tabella Fonti e linguetta (R9c): righe, errori, gruppo da remoto, sezioni vuote nascoste.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import type { SourceOut } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let Table: typeof import("../../src/components/Sources/SourcesTable").default
let Boxes: typeof import("../../src/components/Sources/SourcesTab").SourcesBoxes
let adapterBefore: unknown
let client: typeof import("../../src/client/client.gen").client
let baseBefore: string | undefined

beforeAll(async () => {
  registerDom()
  client = (await import("../../src/client/client.gen")).client
  baseBefore = client.getConfig().baseURL
  client.setConfig({ baseURL: "http://localhost" })
  adapterBefore = client.getConfig().adapter
  client.setConfig({
    adapter: async (config: unknown) => ({
      data: [],
      status: 200,
      statusText: "OK",
      headers: {},
      config,
    }),
  } as never)
  Table = (await import("../../src/components/Sources/SourcesTable")).default
  Boxes = (await import("../../src/components/Sources/SourcesTab")).SourcesBoxes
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
    kind: "adzuna",
    name: "Adzuna",
    config: {},
    status: "attiva",
    last_error: null,
    last_run_at: null,
    created_at: "2026-12-01T10:00:00",
    key_missing: null,
    ...over,
  }) as SourceOut

const ready = (data: SourceOut[]) => ({
  data,
  isPending: false,
  isError: false,
  error: null,
  refetch: (() => Promise.resolve()) as never,
})

describe("tabella Fonti", () => {
  test("una riga per fonte con interruttore, stato e riepilogo", async () => {
    const m = await mountInRouter(
      <Table
        profileId="p"
        sources={[
          src({ id: "a", last_run_at: "2026-12-06T10:30:00" }),
          src({ id: "b", kind: "inpa", name: "inPA", status: "disattiva" }),
        ]}
      />,
    )
    const t = m.container.textContent ?? ""
    expect(t).toContain("Fatto")
    expect(t).toContain("Spenta")
    expect(t).not.toContain("mai")
    expect(
      m.container.querySelector('[role=switch][aria-label="Leggi Adzuna"]'),
    ).not.toBeNull()
    m.unmount()
  })

  test("l'errore sta sotto la riga con il motivo vero e «Spegni la fonte»", async () => {
    const m = await mountInRouter(
      <Table
        profileId="p"
        sources={[
          src({ status: "errore", last_error: "Il sito non risponde" }),
        ]}
      />,
    )
    expect(m.container.textContent).toContain("Il sito non risponde")
    const labels = [...m.container.querySelectorAll("button")].map(
      (b) => b.textContent,
    )
    expect(labels).toContain("Spegni la fonte")
    m.unmount()
  })

  test("gli errori di fila stanno sulla riga della fonte, e quella spenta da sola dice perché", async () => {
    const m = await mountInRouter(
      <Table
        profileId="p"
        sources={[
          src({
            id: "a",
            kind: "remotive",
            name: "Remotive",
            status: "errore",
            last_error: "Il sito non risponde",
            error_streak: 3,
          }),
          src({
            id: "b",
            kind: "remoteok",
            name: "RemoteOK",
            status: "disattiva",
            error_streak: 5,
            auto_off: true,
          }),
          src({
            id: "c",
            kind: "himalayas",
            name: "Himalayas",
            status: "disattiva",
            error_streak: 5,
            auto_off: false,
          }),
        ]}
      />,
    )
    const text = m.container.textContent ?? ""
    expect(text).toContain("3 errori di fila")
    expect(text).toContain("Spenta dopo 5 errori di fila")
    expect(text.match(/errori di fila/g)?.length).toBe(2)
    m.unmount()
  })

  test("riga compatta: nome una volta sola, «Elimina» nel menu e non nella riga", async () => {
    const m = await mountInRouter(
      <Table
        profileId="p"
        sources={[src({ kind: "jsonld", name: "Hacker News" })]}
      />,
    )
    const labels = [...m.container.querySelectorAll("button")].map(
      (b) => b.textContent,
    )
    expect(labels).not.toContain("Elimina")
    expect(
      m.container.querySelector('[aria-label="Altre azioni per Hacker News"]'),
    ).not.toBeNull()
    expect(m.container.textContent?.split("Hacker News").length).toBe(2)
    m.unmount()
  })

  test("fonte API senza chiave in attesa: c'è «Apri Collegamenti»", async () => {
    const m = await mountInRouter(
      <Table
        profileId="p"
        sources={[
          src({ kind: "api", name: "Portale", status: "in_attesa_chiave" }),
        ]}
      />,
    )
    expect(m.container.textContent).toContain("Apri Collegamenti")
    m.unmount()
  })

  test("una fonte da remoto rotta non resta nascosta nel gruppo chiuso", async () => {
    const m = await mountInRouter(
      <Table
        profileId="p"
        sources={[
          src({
            id: "r1",
            kind: "remotive",
            name: "Remotive",
            status: "errore",
          }),
        ]}
      />,
    )
    expect(m.container.textContent).toContain("1 da sistemare")
    expect(
      m.container.querySelector('[aria-label="Leggi Remotive"]'),
    ).not.toBeNull()
    m.unmount()
  })

  test("le fonti da remoto stanno in un gruppo che si apre", async () => {
    const m = await mountInRouter(
      <Table
        profileId="p"
        sources={[
          src({ id: "r1", kind: "remotive", name: "Remotive" }),
          src({
            id: "r2",
            kind: "remoteok",
            name: "Remote OK",
            status: "disattiva",
          }),
        ]}
      />,
    )
    expect(m.container.textContent).toContain("accese 1 su 2")
    expect(
      m.container.querySelector('[aria-label="Leggi Remotive"]'),
    ).toBeNull()
    const open = m.container.querySelector(
      "button[aria-expanded]",
    ) as HTMLButtonElement
    open.click()
    await flush()
    expect(
      m.container.querySelector('[aria-label="Leggi Remotive"]'),
    ).not.toBeNull()
    expect(open.textContent).toBe("Nascondi")
    m.unmount()
  })

  test("la guida email compare solo con la fonte email accesa", async () => {
    const off = await mountInRouter(
      <Table
        profileId="p"
        sources={[src({ kind: "email_alert", status: "disattiva" })]}
      />,
    )
    expect(
      off.container.querySelector("[data-testid=guida-avvisi-email]"),
    ).toBeNull()
    off.unmount()
    const on = await mountInRouter(
      <Table profileId="p" sources={[src({ kind: "email_alert" })]} />,
    )
    expect(
      on.container.querySelector("[data-testid=guida-avvisi-email]"),
    ).not.toBeNull()
    on.unmount()
  })
})

describe("linguetta Fonti", () => {
  test("senza proposte «Siti da imparare» non c'è nel DOM", async () => {
    const m = await mountInRouter(
      <Boxes profileId="p" sources={ready([src({})])} onDone={() => {}} />,
    )
    expect(m.container.textContent).not.toContain("Siti da imparare")
    expect(m.container.textContent).toContain("Adzuna")
    expect(
      m.container.querySelector("#fonti-elenco [data-testid=fonti-riepilogo]")
        ?.textContent,
    ).toBe("1 attive su 1 · 1 nella ricerca automatica")
    m.unmount()
  })

  test("senza nessuna fonte dice «Nessuna fonte configurata»", async () => {
    const m = await mountInRouter(
      <Boxes profileId="p" sources={ready([])} onDone={() => {}} />,
    )
    expect(m.container.textContent).toContain("Nessuna fonte configurata")
    m.unmount()
  })

  test("durante il caricamento si vedono righe finte, con l'errore c'è «Riprova»", async () => {
    const wait = await mountInRouter(
      <Boxes
        profileId="p"
        sources={{ ...ready([]), isPending: true, data: undefined }}
        onDone={() => {}}
      />,
    )
    expect(
      wait.container.querySelector("[data-testid=fonti-caricamento]"),
    ).not.toBeNull()
    wait.unmount()
    const bad = await mountInRouter(
      <Boxes
        profileId="p"
        sources={{ ...ready([]), isError: true, data: undefined }}
        onDone={() => {}}
      />,
    )
    expect(
      [...bad.container.querySelectorAll("button")].map((b) => b.textContent),
    ).toContain("Riprova")
    bad.unmount()
  })
})
