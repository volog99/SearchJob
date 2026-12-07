// Finestra del monitor (spec 2026-12-05-monitor): raggruppamento, filtri, frasi, elenco e scorrimento.
import { afterAll, beforeAll, describe, expect, spyOn, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { AxiosError } from "axios"
import { act } from "react"

import {
  LoginService,
  type MonitorEntry,
  MonitorService,
} from "../../src/client"
import {
  EMPTY,
  isRunning,
  MAX_ROWS,
  matches,
  reduce,
  type State,
  statusOf,
  visibleRows,
} from "../../src/components/Monitor/model"
import {
  details,
  formatSeconds,
  groupTitle,
  phrase,
  TASK_NAMES,
} from "../../src/components/Monitor/phrases"
import { readStatus } from "../../src/components/Monitor/status"
import { isSessionExpired } from "../../src/lib/apiErrors"
import { mount, registerDom, unregisterDom } from "./dom"

type Ev = MonitorEntry["event"]

let n = 0
function entry(
  event: Ev,
  row: string,
  phase: MonitorEntry["phase"] = "info",
  activity: string | null = null,
): MonitorEntry {
  n += 1
  return {
    id: `boot:${n}`,
    at: "2026-12-05T13:32:00Z",
    activity_id: activity,
    row_id: row,
    phase,
    event,
  }
}
const run = (...entries: MonitorEntry[]) => entries.reduce<State>(reduce, EMPTY)

const task: Ev = {
  type: "attivita",
  kind: "lavoro",
  name: "document.analyze",
  status: "in_corso",
}
const source = (extra: Partial<Extract<Ev, { type: "fonte" }>> = {}): Ev => ({
  type: "fonte",
  kind: "rss",
  name: "Indeed",
  outcome: "in_corso",
  ...extra,
})
const ai: Ev = {
  type: "ai",
  role: "valutatore",
  provider: "ollama",
  model: "qwen3",
  local: true,
  outcome: "ok",
}

describe("reduce", () => {
  test("le righe di un'attività stanno nello stesso gruppo, con la testata", () => {
    const s = run(
      entry(task, "a1", "inizio", "a1"),
      entry(source(), "r1", "inizio", "a1"),
      entry(ai, "r2", "info", "a1"),
      entry(ai, "r3"),
    )
    expect(s.groups.map((g) => g.id)).toEqual(["a1", "r3"])
    expect(s.groups[0].head?.event.type).toBe("attivita")
    expect(s.groups[0].rows.map((r) => r.id)).toEqual(["r1", "r2"])
  })

  test("la fine aggiorna la riga; senza inizio la crea", () => {
    const s = run(
      entry(source(), "r1", "inizio"),
      entry(source({ outcome: "ok", jobs: 3 }), "r1", "fine"),
      entry(source({ outcome: "errore" }), "r2", "fine"),
    )
    expect(s.groups).toHaveLength(2)
    expect(s.groups[0].rows).toHaveLength(1)
    expect(s.groups[0].rows[0].phase).toBe("fine")
    expect(isRunning(s.groups[0].rows[0])).toBe(false)
    expect(s.groups[1].rows[0].phase).toBe("fine")
  })

  test("una voce ripetuta non raddoppia e non riporta indietro la riga", () => {
    const start = entry(source(), "r1", "inizio")
    const end = entry(source({ outcome: "ok" }), "r1", "fine")
    const s = run(start, end, start, end)
    expect(s.groups[0].rows).toHaveLength(1)
    expect(s.groups[0].rows[0].phase).toBe("fine")
  })

  test("«azzera» svuota", () => {
    expect(reduce(run(entry(ai, "r1")), "azzera")).toEqual(EMPTY)
  })

  test("al massimo 500 righe: escono le più vecchie", () => {
    const many = Array.from({ length: MAX_ROWS + 3 }, (_, i) =>
      entry(ai, `x${i}`),
    )
    const s = run(...many)
    expect(MAX_ROWS).toBe(500)
    expect(s.groups).toHaveLength(500)
    expect(s.groups[0].id).toBe("x3")
  })
})

describe("filtri", () => {
  const s = run(
    entry(task, "a1", "inizio", "a1"),
    entry(source({ outcome: "errore" }), "r1", "fine", "a1"),
    entry(ai, "r2", "fine", "a1"),
    entry(ai, "r3", "fine"),
  )
  test("Tutto, AI, Fonti, Errori", () => {
    const [group, single] = s.groups
    expect(visibleRows(group, "tutto")).toHaveLength(2)
    expect(visibleRows(group, "ai").map((r) => r.id)).toEqual(["r2"])
    expect(visibleRows(group, "fonti").map((r) => r.id)).toEqual(["r1"])
    expect(visibleRows(group, "errori").map((r) => r.id)).toEqual(["r1"])
    expect(matches(single, "ai")).toBe(true)
    expect(matches(single, "fonti")).toBe(false)
    expect(matches(single, "errori")).toBe(false)
  })

  test("un'attività fallita senza righe compare tra gli errori", () => {
    const failed = run(entry({ ...task, status: "errore" }, "a2", "fine", "a2"))
      .groups[0]
    expect(matches(failed, "errori")).toBe(true)
    expect(matches(failed, "ai")).toBe(false)
  })

  test("un ruolo AI senza modelli è un errore, il lavoro resta «fatto»", () => {
    const notRun: Ev = {
      type: "ai_non_usata",
      role: "valutatore_lotto",
      reason: "nessun_modello",
    }
    const [group] = run(
      entry(task, "a3", "inizio", "a3"),
      entry(notRun, "r4", "info", "a3"),
      entry({ ...task, status: "fatto" }, "a3", "fine", "a3"),
    ).groups
    expect(statusOf(group.head!.event)?.word).toBe("fatto")
    expect(visibleRows(group, "errori").map((r) => r.id)).toEqual(["r4"])
    expect(visibleRows(group, "ai").map((r) => r.id)).toEqual(["r4"])
    expect(matches(group, "errori")).toBe(true)
    expect(phrase(notRun, { valutatore_lotto: "Valutatore" })).toBe(
      "AI non usata: Valutatore · nessun modello AI collegato",
    )
  })
})

describe("frasi", () => {
  const failure = { category: "rete", error_class: "ConnectError" } as const
  const cases: Ev[] = [
    task,
    { type: "attivita", kind: "pianificazione", name: "" },
    ai,
    { type: "ai", role: "", provider: "", local: false },
    { type: "ai_salto", role: "", reason: "budget" },
    { type: "ai_non_usata", role: "", reason: "tutti_saltati" },
    { type: "verifica", provider: "" },
    { type: "fonte", kind: "rss" },
    { type: "documento" },
    { type: "errore_server", method: "GET" },
    { type: "scoperta", operation: "siti" },
    { type: "aziende" },
    { type: "link", checked: 0, dead: 0 },
    { type: "import", origin: "testo" },
    { type: "ripiego" },
    { type: "affinita", jobs: 0 },
  ]

  test("ogni tipo ha una frase, anche con i campi vuoti", () => {
    for (const event of cases) {
      const text = phrase(event)
      expect(text.length).toBeGreaterThan(0)
      expect(text).not.toMatch(/undefined|null|NaN|· ·|· *$/)
      expect(details(event).join(" ")).not.toMatch(/undefined|null|NaN/)
    }
  })

  test("fonte, AI, documento, categoria dell'errore e secondi in italiano", () => {
    expect(phrase(source({ outcome: "ok", jobs: 34, seconds: 2.1 }))).toBe(
      "Fonte Indeed · 34 annunci · 2,1 s",
    )
    expect(phrase(source({ outcome: "errore", seconds: 10, failure }))).toBe(
      "Fonte Indeed · rete · 10 s",
    )
    expect(phrase(ai, { valutatore: "Valutatore" })).toBe(
      "AI: Valutatore · sul PC · qwen3",
    )
    expect(
      phrase({ type: "documento", document_type: "Carta d'identità" }),
    ).toBe("Documento: Carta d'identità")
    expect(formatSeconds(125)).toBe("2 min 5 s")
    expect(
      details({ ...ai, input_tokens: 1820, output_tokens: 410 }),
    ).toContain("1.820 + 410 token")
  })

  test("esito con la parola", () => {
    expect(statusOf(source())).toEqual({ kind: "running", word: "in corso" })
    expect(statusOf(source({ outcome: "ok" }))?.word).toBe("fatto")
    expect(statusOf(source({ outcome: "rimandata" }))?.word).toBe("rimandata")
    expect(statusOf(source({ outcome: "errore" }))?.kind).toBe("error")
    expect(statusOf({ type: "documento" })).toBeNull()
  })

  test("titolo del gruppo: nome del lavoro, ripiego, ruolo", () => {
    const one = (e: Ev, act: string | null = null) =>
      groupTitle(run(entry(e, act ?? "r", "info", act)).groups[0], {
        valutatore: "Valutatore",
      })
    expect(one(task, "a")).toBe("Analisi di un documento")
    expect(one({ ...task, name: "nuovo.lavoro" }, "a")).toBe(
      "Operazione in corso",
    )
    expect(
      one({ type: "attivita", kind: "pianificazione", name: "x" }, "a"),
    ).toBe("Pianificazione")
    expect(one(ai)).toBe("Valutatore")
  })

  test("i nomi dei lavori sono quelli di core/task_labels.py", () => {
    const py = readFileSync(
      join(import.meta.dir, "../../../backend/searchjob/core/task_labels.py"),
      "utf-8",
    )
    const pairs = [...py.matchAll(/"([a-z_.]+)": "([^"]+)"/g)]
    expect(pairs.length).toBeGreaterThan(5)
    for (const [, kind, label] of pairs) expect(TASK_NAMES[kind]).toBe(label)
  })
})

describe("elenco", () => {
  let List: typeof import("../../src/components/Monitor/EventList").default
  beforeAll(async () => {
    registerDom()
    List = (await import("../../src/components/Monitor/EventList")).default
  })
  afterAll(unregisterDom)

  const now = Date.parse("2026-12-05T13:32:07Z")
  const state = run(
    entry(source(), "r1", "inizio"),
    entry({ ...ai, input_tokens: 5, output_tokens: 2 }, "r2", "fine"),
  )

  test("riga a tre colonne: ora in mono, testo, esito; figlie rientrate", () => {
    const m = mount(
      <List groups={state.groups} filter="tutto" now={now} roles={{}} />,
    )
    const line = m.container.querySelector(
      "[data-testid=monitor-riga] > :first-child",
    ) as HTMLElement
    expect(line.className).toContain("grid-cols-[44px_minmax(0,1fr)_auto]")
    expect(line.className).toContain("min-h-8")
    const time = line.firstElementChild as HTMLElement
    expect(time.textContent).toMatch(/^\d\d:\d\d$/)
    expect(time.className).toContain("font-mono")
    expect(line.parentElement?.parentElement?.className).toContain("pl-4")
    m.unmount()
  })

  test("testata, filtri uniti e avvisi come il resto del progetto", () => {
    const src = readFileSync(
      join(import.meta.dir, "../../src/components/Monitor/MonitorWindow.tsx"),
      "utf-8",
    )
    for (const part of ["h-10", "bg-[var(--s2)]", "shadow-seg", "<Alert"])
      expect(src.includes(part)).toBe(true)
    expect(src.includes("bg-warning-soft")).toBe(false)
  })

  test("senza eventi lo dice", () => {
    const m = mount(<List groups={[]} filter="tutto" now={now} roles={{}} />)
    expect(m.container.textContent).toContain("Ancora nessun evento")
    m.unmount()
  })

  test("secondi che scorrono e dettaglio al clic", () => {
    const m = mount(
      <List groups={state.groups} filter="tutto" now={now} roles={{}} />,
    )
    expect(m.container.textContent).toContain("in corso")
    expect(m.container.textContent).toContain("7 s")
    m.rerender(
      <List groups={state.groups} filter="tutto" now={now + 2000} roles={{}} />,
    )
    expect(m.container.textContent).toContain("9 s")
    expect(m.container.textContent).not.toContain("token")
    const buttons = m.container.querySelectorAll<HTMLButtonElement>(
      "button[aria-expanded]",
    )
    act(() => buttons[buttons.length - 1].click())
    expect(m.container.textContent).toContain("5 + 2 token")
    m.unmount()
  })

  test("filtro senza righe: lo dice", () => {
    const m = mount(<List groups={[]} filter="errori" now={now} roles={{}} />)
    expect(m.container.textContent).toContain("Nessun errore")
    m.unmount()
  })

  test("se si è in su non scorre e compare «Vai in fondo»", () => {
    const m = mount(
      <List groups={state.groups} filter="tutto" now={now} roles={{}} />,
    )
    const box = m.container.querySelector<HTMLElement>(
      "[data-testid=monitor-elenco]",
    ) as HTMLElement
    let top = 0
    Object.defineProperties(box, {
      scrollHeight: { value: 1000, configurable: true },
      clientHeight: { value: 200, configurable: true },
      scrollTop: {
        get: () => top,
        set: (v: number) => {
          top = v
        },
        configurable: true,
      },
    })
    const toBottom = () =>
      [...m.container.querySelectorAll("button")].find((b) =>
        b.textContent?.includes("Vai in fondo"),
      )
    top = 100
    act(() => {
      box.dispatchEvent(new Event("scroll", { bubbles: true }))
    })
    const more = run(entry(ai, "r9")).groups
    m.rerender(
      <List
        groups={[...state.groups, ...more]}
        filter="tutto"
        now={now}
        roles={{}}
      />,
    )
    expect(top).toBe(100)
    expect(toBottom()).toBeDefined()
    act(() => toBottom()?.click())
    expect(top).toBe(1000)
    expect(toBottom()).toBeUndefined()
    m.unmount()
  })
})

let useStream: typeof import("../../src/components/Monitor/useMonitorStream").useMonitorStream
const box = {} as { live: ReturnType<typeof useStream> }
function Probe() {
  box.live = useStream()
  return null
}

describe("flusso", () => {
  let client: typeof import("../../src/client/client.gen").client
  const realFetch = globalThis.fetch
  const realSetTimeout = globalThis.setTimeout
  let before: string | undefined

  beforeAll(async () => {
    registerDom()
    client = (await import("../../src/client/client.gen")).client
    before = client.getConfig().baseURL
    client.setConfig({ baseURL: "http://localhost" })
    useStream = (await import("../../src/components/Monitor/useMonitorStream"))
      .useMonitorStream
  })
  afterAll(() => {
    globalThis.fetch = realFetch
    client.setConfig({ baseURL: before })
    unregisterDom()
  })

  const sse = (...blocks: string[]) =>
    ({
      ok: true,
      status: 200,
      body: new ReadableStream({
        start(c) {
          c.enqueue(new TextEncoder().encode(blocks.join("")))
          c.close()
        },
      }),
    }) as unknown as Response
  const block = (e: MonitorEntry) =>
    `event: evento\nid: ${e.id}\ndata: ${JSON.stringify(e)}\n\n`
  const until = async (ok: () => boolean) => {
    for (let i = 0; i < 300 && !ok(); i++)
      await act(() => new Promise<void>((r) => realSetTimeout(r, 10)))
    expect(ok()).toBe(true)
  }
  function probe() {
    localStorage.setItem("access_token", "t")
    return { box, ...mount(<Probe />) }
  }

  test("riprende dall'ultimo id, azzera, pausa, accesso perso", async () => {
    const first = entry(ai, "p1", "fine")
    const second = entry(ai, "p2", "fine")
    const third = entry(ai, "p3", "fine")
    const replies: Response[] = [sse(block(first))]
    const asked: (string | null)[] = []
    globalThis.fetch = (async (request: Request) => {
      asked.push(request.headers.get("Last-Event-ID"))
      return replies.shift() ?? sse()
    }) as unknown as typeof fetch

    const m = probe()
    const ids = () => m.box.live.groups.map((g) => g.id).join()
    await until(() => ids() === "p1")
    expect(m.box.live.connected).toBe(true)

    // la chiusura regolare non è un errore: si ricollega con l'ultimo id, senza doppioni
    replies.push(sse(block(first), block(second)))
    await until(() => ids() === "p1,p2")
    expect(asked).toContain(first.id)
    expect(m.box.live.connected).toBe(true)

    act(() => m.box.live.setPaused(true))
    replies.push(sse("event: azzera\ndata: {}\n\n", block(third)))
    await until(() => asked.at(-1) === third.id)
    expect(ids()).toBe("p1,p2")
    act(() => m.box.live.setPaused(false))
    expect(ids()).toBe("p3")

    replies.push({ ok: false, status: 403 } as Response)
    await until(() => m.box.live.denied)
    expect(ids()).toBe("")
    m.unmount()
  })

  const unauthorized = () => {
    const response = { status: 401 } as never
    return new AxiosError("401", "ERR", undefined, undefined, response)
  }

  test("stato: dopo l'accesso automatico un 401 non fa uscire dall'account", async () => {
    const login = spyOn(LoginService, "loginAuto").mockImplementation(
      (async () => ({ data: { access_token: "nuovo" } })) as never,
    )
    const read = spyOn(MonitorService, "monitorStatus")
    try {
      // il token nuovo funziona: si rilegge subito
      read.mockImplementationOnce((async () => {
        throw unauthorized()
      }) as never)
      read.mockImplementationOnce((async () => ({
        data: { ollama: "spento" },
      })) as never)
      expect(await readStatus()).toEqual({ ollama: "spento" } as never)

      // ancora 401: «negato», mai un errore che il gestore globale legge come sessione scaduta
      read.mockImplementation((async () => {
        throw unauthorized()
      }) as never)
      expect(await readStatus()).toBe("negato")

      // la rilettura fallisce per altro: errore che non è un 401
      read.mockImplementationOnce((async () => {
        throw unauthorized()
      }) as never)
      read.mockImplementationOnce((async () => {
        throw new Error("rete")
      }) as never)
      const failure = await readStatus().catch((e) => e)
      expect(failure).toBeInstanceOf(Error)
      expect(isSessionExpired(failure)).toBe(false)
      expect(localStorage.getItem("access_token")).toBe("nuovo")
    } finally {
      read.mockRestore()
      login.mockRestore()
    }
  })

  test("un accesso automatico che finisce dopo il riavvio non tocca la finestra", async () => {
    let fail!: () => void
    const pending = new Promise<never>((_, reject) => {
      fail = () => reject(new Error("spento"))
    })
    const login = spyOn(LoginService, "loginAuto").mockImplementation(
      (() => pending) as never,
    )
    const replies = [{ ok: false, status: 401 } as Response]
    globalThis.fetch = (async () =>
      replies.shift() ?? sse()) as unknown as typeof fetch
    try {
      const m = probe()
      await until(() => login.mock.calls.length === 1)
      act(() => {
        localStorage.setItem("access_token", "altro")
        window.dispatchEvent(
          new StorageEvent("storage", {
            key: "access_token",
            newValue: "altro",
          }),
        )
      })
      await act(async () => {
        fail()
        await new Promise<void>((r) => realSetTimeout(r, 20))
      })
      expect(m.box.live.denied).toBe(false)
      m.unmount()
    } finally {
      login.mockRestore()
    }
  })

  test("l'uscita in un'altra finestra svuota e ferma", async () => {
    const replies = [sse(block(entry(ai, "u1", "fine")))]
    globalThis.fetch = (async () =>
      replies.shift() ?? sse()) as unknown as typeof fetch
    const m = probe()
    await until(() => m.box.live.groups.length === 1)
    act(() => {
      localStorage.removeItem("access_token")
      window.dispatchEvent(
        new StorageEvent("storage", { key: "access_token", newValue: null }),
      )
    })
    expect(m.box.live.denied).toBe(true)
    expect(m.box.live.groups).toHaveLength(0)
    m.unmount()
  })
})
