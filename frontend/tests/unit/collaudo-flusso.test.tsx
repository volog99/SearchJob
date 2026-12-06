// Flusso dal vivo del collaudo (useLiveStream + useCollaudoStream) e tasti della scheda.
import { afterAll, beforeAll, describe, expect, spyOn, test } from "bun:test"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act } from "react"

import {
  type CollaudoAttempt,
  type CollaudoItem,
  type CollaudoRound,
  CollaudoService,
} from "../../src/client"
import { applyAttempt, type States } from "../../src/components/Collaudo/model"
import { mount, registerDom, unregisterDom } from "./dom"

beforeAll(registerDom)
afterAll(unregisterDom)

type Opts = {
  fetch: (r: Request) => Promise<Response>
  onSseEvent: (e: { event?: string; data?: unknown; id?: string }) => void
}
const realSetTimeout = globalThis.setTimeout
const wait = (ms = 10) =>
  act(() => new Promise<void>((r) => realSetTimeout(r, ms)))
const until = async (ok: () => boolean) => {
  for (let i = 0; i < 300 && !ok(); i++) await wait()
  expect(ok()).toBe(true)
}

let n = 100
const attempt = (
  voce: string,
  colonna: "carlo" | "capo",
  esito: CollaudoAttempt["esito"],
): CollaudoAttempt => {
  n += 1
  return {
    voce,
    colonna,
    esito,
    prova: n,
    inizio: "2026-12-05T13:30:00Z",
    fine: "2026-12-05T13:32:00Z",
    inizio_stimato: false,
    monitor_parziale: false,
  }
}
const states = (...list: CollaudoAttempt[]): States =>
  list.reduce<States>((s, a) => applyAttempt(s, a), {})

let useStream: typeof import("../../src/components/Collaudo/useCollaudoStream").useCollaudoStream
const box = {} as { live: ReturnType<typeof useStream> }
let initial: States | undefined
let resets = 0
function Probe() {
  box.live = useStream(initial, () => {
    resets += 1
  })
  return null
}

describe("useCollaudoStream", () => {
  let script: ((o: Opts) => Promise<void>)[] = []
  const realFetch = globalThis.fetch
  let spy: { mockRestore: () => void }

  beforeAll(async () => {
    useStream = (
      await import("../../src/components/Collaudo/useCollaudoStream")
    ).useCollaudoStream
    spy = spyOn(CollaudoService, "collaudoStream").mockImplementation(((
      o: Opts,
    ) => {
      const step = script.shift()
      return (async () => {
        if (step) await step(o)
        else await new Promise((r) => realSetTimeout(r, 50))
        return { stream: (async function* () {})() }
      })()
    }) as never)
  })
  afterAll(() => {
    spy.mockRestore()
    globalThis.fetch = realFetch
  })
  const event = (o: Opts, name: string, a?: CollaudoAttempt) =>
    o.onSseEvent({ event: name, data: a ?? {}, id: `1:${a?.prova ?? 0}` })
  const start = () => {
    localStorage.setItem("access_token", "t")
    return mount(<Probe />)
  }

  test("unisce lo stato iniziale, applica gli esiti, azzera e rilegge", async () => {
    resets = 0
    const a1 = attempt("S1", "carlo", "ok")
    const a2 = attempt("S2", "capo", "difetto")
    const a1b = attempt("S1", "carlo", "difetto") // più recente
    initial = states(a1)
    script = [
      async (o) => {
        event(o, "esito", a2)
        event(o, "esito", a1b)
        event(o, "esito", a1) // ripetuto e in ritardo: non fa tornare indietro
      },
    ]
    const m = start()
    await until(() => box.live.states.S2?.capo?.esito === "difetto")
    expect(box.live.states.S1?.carlo?.esito).toBe("difetto")

    script = [async (o) => event(o, "azzera")]
    await until(() => resets === 1)
    expect(box.live.states).toEqual({})
    m.unmount()
  })

  test("un 403 ferma il flusso e svuota lo stato", async () => {
    initial = states(attempt("S3", "carlo", "ok"))
    globalThis.fetch = (async () =>
      ({ ok: false, status: 403 }) as Response) as unknown as typeof fetch
    script = [
      async (o) => {
        await o.fetch(new Request("http://localhost/x"))
      },
    ]
    const m = start()
    await until(() => box.live.denied)
    expect(box.live.states).toEqual({})
    globalThis.fetch = realFetch
    m.unmount()
  })

  test("reset toglie gli esiti del giro vecchio", async () => {
    initial = states(attempt("S4", "carlo", "ok"))
    script = []
    const m = start()
    await until(() => box.live.states.S4 !== undefined)
    act(() => box.live.reset())
    expect(box.live.states).toEqual({})
    m.unmount()
  })
})

describe("scheda: tasti con il modulo aperto", () => {
  const item: CollaudoItem = {
    id: "T-01",
    g: "G01",
    pagina: "p",
    elemento: "Voce di prova",
    tipo: "t",
    passi: ["uno"],
    atteso: "a",
    esterno: "no",
    api: "",
    noti: "",
    tolta: false,
  }
  const round: CollaudoRound = {
    numero: 1,
    cartella: "1-20261206",
    versione: "abcdef0",
    aperto: "2026-12-06T10:00:00Z",
    hash_voci: "x",
  }
  test("Esc e Alt+frecce non fanno nulla mentre si scrive; Alt+← non va al browser", async () => {
    const { default: ItemSheet } = await import(
      "../../src/components/Collaudo/ItemSheet"
    )
    const begin = spyOn(CollaudoService, "collaudoBegin").mockImplementation(
      (() =>
        Promise.resolve({ data: { inizio: "2026-12-06T10:00:00Z" } })) as never,
    )
    const hist = spyOn(CollaudoService, "collaudoHistory").mockImplementation(
      (() => Promise.resolve({ data: [] })) as never,
    )
    const calls: string[] = []
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    })
    const view = mount(
      <QueryClientProvider client={qc}>
        <ItemSheet
          item={item}
          group={undefined}
          neighbours={{ prev: "P", next: "N" }}
          ids={["T-01"]}
          nextTodo={null}
          states={{}}
          own="capo"
          viewing={round}
          rounds={[round]}
          readOnly={false}
          onBack={() => calls.push("back")}
          onNavigate={(id) => calls.push(`nav:${id}`)}
          onSaved={() => {}}
        />
      </QueryClientProvider>,
    )
    const key = (k: string, alt = false) => {
      const ev = new KeyboardEvent("keydown", {
        key: k,
        altKey: alt,
        bubbles: true,
        cancelable: true,
      })
      act(() => {
        window.dispatchEvent(ev)
      })
      return ev
    }
    // senza modulo: Alt+← naviga e il browser non torna indietro
    expect(key("ArrowLeft", true).defaultPrevented).toBe(true)
    expect(calls).toEqual(["nav:P"])

    const start = [...view.container.querySelectorAll("button")].find((b) =>
      b.textContent?.includes("Inizia prova"),
    ) as HTMLButtonElement
    await act(async () => start.click())
    await until(
      () =>
        view.container.querySelector("[data-testid=collaudo-modulo]") !== null,
    )
    calls.length = 0
    key("Escape")
    key("ArrowRight", true)
    expect(calls).toEqual([])
    view.unmount()
    begin.mockRestore()
    hist.mockRestore()
  })
})
