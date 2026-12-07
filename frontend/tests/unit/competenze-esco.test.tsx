// Competenze richieste (T3) e dati ESCO scaricati dall'app (T3b): risposte del server finte, nessuna rete.
import {
  afterAll,
  afterEach,
  beforeAll,
  describe,
  expect,
  spyOn,
  test,
} from "bun:test"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act } from "react"

import {
  AffinityService,
  type EscoStatus,
  type SkillDemandView,
} from "../../src/client"
import { mount, registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

type Esco = typeof import("../../src/components/Common/EscoDownload")
let SkillDemand: typeof import("../../src/components/Profile/SkillDemand").default
let EscoDownload: Esco["default"]
let escoLine: Esco["escoLine"]

beforeAll(async () => {
  registerDom() // prima dei componenti con Radix
  SkillDemand = (await import("../../src/components/Profile/SkillDemand"))
    .default
  ;({ default: EscoDownload, escoLine } = await import(
    "../../src/components/Common/EscoDownload"
  ))
})
afterAll(unregisterDom)

const spies: { mockRestore: () => void }[] = []
afterEach(() => {
  for (const s of spies.splice(0)) s.mockRestore()
})

const reply = <T,>(data: T) => Promise.resolve({ data }) as never

function demand(view: SkillDemandView) {
  const get = spyOn(AffinityService, "skillDemand").mockImplementation(() =>
    reply(view),
  )
  const prepare = spyOn(
    AffinityService,
    "skillDemandPrepare",
  ).mockImplementation(() =>
    reply({ status: "preparing", message: "Sto preparando" }),
  )
  spies.push(get, prepare)
  return { get, prepare }
}

function esco(...states: EscoStatus[]) {
  let current = states[0]
  const status = spyOn(AffinityService, "escoStatus").mockImplementation(() =>
    reply(current),
  )
  const download = spyOn(AffinityService, "escoDownload").mockImplementation(
    () => {
      current = states[1] ?? current
      return reply(current)
    },
  )
  spies.push(status, download)
  return { status, download, set: (s: EscoStatus) => (current = s) }
}

const buttons = (root: HTMLElement) =>
  [...root.querySelectorAll("button")].map((b) => b.textContent?.trim())

describe("riquadro Competenze richieste", () => {
  test("con «todo» chiede POST …/skill-demand/prepare una volta", async () => {
    const { prepare } = demand({ status: "todo", message: "" })
    const m = await mountInRouter(<SkillDemand profileId="p1" />)
    await flush()
    expect(prepare.mock.calls.length).toBe(1)
    expect(prepare.mock.calls[0]?.[0]).toEqual({
      path: { profile_id: "p1" },
    })
    m.unmount()
  })

  test("con «error» compare «Riprova»", async () => {
    const { prepare } = demand({
      status: "error",
      message: "Non sono riuscito a preparare le competenze.",
    })
    const m = await mountInRouter(<SkillDemand profileId="p1" />)
    await flush()
    expect(buttons(m.container)).toContain("Riprova")
    expect(prepare.mock.calls.length).toBe(0)
    m.unmount()
  })

  test("senza ESCO: «Dati ESCO non ancora scaricati» e «Scarica» avvia lo scaricamento", async () => {
    demand({ status: "no_esco", message: "Serve ESCO." })
    const api = esco(
      { state: "missing", message: "Dati ESCO non ancora scaricati." },
      { state: "downloading", progress: 0 },
    )
    const m = await mountInRouter(<SkillDemand profileId="p1" />)
    await flush()
    const box = m.container.querySelector("[data-testid=dati-esco]")
    expect(box?.textContent).toContain("Dati ESCO non ancora scaricati.")
    const scarica = [...m.container.querySelectorAll("button")].find(
      (b) => b.textContent === "Scarica",
    )
    await act(async () => scarica?.click())
    await flush()
    expect(api.download.mock.calls.length).toBe(1)
    expect(m.container.textContent).toContain("Dati ESCO in scaricamento (0%).")
    expect(m.container.querySelector("[role=progressbar]")).not.toBeNull()
    expect(buttons(m.container)).not.toContain("Scarica")
    m.unmount()
  })
})

describe("dati ESCO", () => {
  const tree = (qc: QueryClient, onReady?: () => void) => (
    <QueryClientProvider client={qc}>
      <EscoDownload onReady={onReady} />
    </QueryClientProvider>
  )
  const client = () =>
    new QueryClient({ defaultOptions: { queries: { retry: false } } })

  test("errore senza rete: il messaggio del server e «Riprova»", async () => {
    const message =
      "Non riesco a raggiungere il sito ESCO della Commissione europea: controlla la connessione e riprova."
    esco({ state: "error", message })
    const m = mount(tree(client()))
    await flush()
    expect(m.container.textContent).toContain(message)
    expect(buttons(m.container)).toEqual(["Riprova"])
    m.unmount()
  })

  test("a scaricamento finito non mostra nulla e chi lo usa rilegge i dati", async () => {
    const api = esco({ state: "downloading", progress: 40 })
    const qc = client()
    let ready = 0
    const m = mount(tree(qc, () => ready++))
    await flush()
    expect(m.container.textContent).toContain(
      "Dati ESCO in scaricamento (40%).",
    )
    api.set({ state: "ready" })
    await act(() => qc.invalidateQueries())
    await flush()
    expect(m.container.textContent).toBe("")
    expect(ready).toBe(1)
    m.unmount()
  })

  test("già pronti: nessun riquadro e nessuna rilettura", async () => {
    esco({ state: "ready" })
    let ready = 0
    const m = mount(tree(client(), () => ready++))
    await flush()
    expect(m.container.textContent).toBe("")
    expect(ready).toBe(0)
    m.unmount()
  })

  test("mentre scarica: fase, minuti stimati e annuncio solo del testo di stato", async () => {
    esco({
      state: "downloading",
      progress: 40,
      detail: "Mestieri, pagina 7 di 31 · circa 12 minuti",
    })
    const m = mount(tree(client()))
    await flush()
    const live = m.container.querySelector("[aria-live]")
    expect(live?.textContent).toContain("Dati ESCO in scaricamento (40%).")
    expect(live?.textContent).toContain(
      "Mestieri, pagina 7 di 31 · circa 12 minuti",
    )
    expect(m.container.querySelectorAll("[aria-live]").length).toBe(1)
    expect(live?.querySelector("button, [role=progressbar]")).toBeNull()
    m.unmount()
  })

  test("stato illeggibile: il riquadro lo dice e si può riprovare", async () => {
    const read = spyOn(AffinityService, "escoStatus").mockImplementation(() =>
      Promise.reject(new Error("rete")),
    )
    spies.push(read)
    const m = mount(tree(client()))
    await flush()
    expect(m.container.querySelector("[role=alert]")?.textContent).toBe(
      "Non riesco a leggere lo stato dei dati ESCO.",
    )
    const retry = [...m.container.querySelectorAll("button")].find(
      (b) => b.textContent === "Riprova",
    )
    await act(async () => retry?.click())
    await flush()
    expect(read.mock.calls.length).toBe(2)
    m.unmount()
  })

  test("frasi per ogni stato", () => {
    expect(escoLine({ state: "missing" })).toBe(
      "Dati ESCO non ancora scaricati.",
    )
    expect(escoLine({ state: "downloading", progress: 12 })).toBe(
      "Dati ESCO in scaricamento (12%).",
    )
    expect(escoLine({ state: "error", message: "Rete giù" })).toBe("Rete giù")
    expect(escoLine({ state: "ready" })).toBe("")
  })
})
