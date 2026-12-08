// Tempo del capo sulla candidatura (spec funzioni §2.9): conta solo con la pagina visibile e un input recente,
// una sola candidatura alla volta, e manda i secondi all'uscita.
import {
  afterAll,
  afterEach,
  beforeAll,
  describe,
  expect,
  test,
} from "bun:test"

import useActiveTime, {
  createActiveTimer,
} from "../../src/components/Applications/useActiveTime"
import { mount, registerDom, unregisterDom } from "./dom"

describe("conto del tempo attivo", () => {
  test("senza input non conta; dopo 60 s di fermo si ferma", () => {
    let now = 0
    let visible = true
    const timer = createActiveTimer(
      () => now,
      () => visible,
    )
    const run = (seconds: number) => {
      for (let i = 0; i < seconds; i++) {
        now += 1000
        timer.tick()
      }
    }
    run(10)
    expect(timer.take()).toBe(0)
    timer.input()
    run(200)
    expect(timer.take()).toBe(60)
    timer.input()
    visible = false
    run(10)
    expect(timer.take()).toBe(0)
  })
})

const sent: [string, number][] = []
const send = (id: string, _profile: string, seconds: number) => {
  sent.push([id, seconds])
}
function Probe({ id }: { id: string | null }) {
  useActiveTime(id, "profilo", send)
  return null
}

function Real() {
  useActiveTime("candidatura", "profilo")
  return null
}

describe("useActiveTime", () => {
  const realInterval = globalThis.setInterval
  const realClear = globalThis.clearInterval
  let ticks = new Map<number, () => void>()
  let seq = 0

  beforeAll(() => {
    registerDom()
    globalThis.setInterval = ((fn: () => void) => {
      ticks.set(++seq, fn)
      return seq
    }) as unknown as typeof setInterval
    globalThis.clearInterval = ((id: number) => {
      ticks.delete(id)
    }) as unknown as typeof clearInterval
  })
  afterEach(() => {
    ticks = new Map()
  })
  afterAll(() => {
    globalThis.setInterval = realInterval
    globalThis.clearInterval = realClear
    unregisterDom()
  })

  const second = () => {
    for (const fn of ticks.values()) fn()
  }
  const input = () => window.dispatchEvent(new Event("keydown"))

  test("conta solo l'ultima aperta e manda i secondi all'uscita", () => {
    sent.length = 0
    const pane = mount(<Probe id="dettaglio" />)
    input()
    second()
    second()
    const dialog = mount(<Probe id="anteprima" />)
    input()
    second()
    dialog.unmount()
    second()
    pane.unmount()
    expect(sent).toEqual([
      ["anteprima", 1],
      ["dettaglio", 3],
    ])
  })

  test("senza candidatura o senza secondi non manda nulla", () => {
    sent.length = 0
    const none = mount(<Probe id={null} />)
    input()
    second()
    none.unmount()
    mount(<Probe id="ferma" />).unmount()
    expect(sent).toEqual([])
  })

  // la scheda chiusa o ricaricata interrompe XHR: serve fetch con keepalive
  test("la richiesta sopravvive alla chiusura e porta il token", () => {
    const realFetch = globalThis.fetch
    const calls: [string, RequestInit][] = []
    globalThis.fetch = (async (url: string, init: RequestInit) => {
      calls.push([url, init])
      return new Response(null, { status: 204 })
    }) as unknown as typeof fetch
    localStorage.setItem("access_token", "finto")
    const view = mount(<Real />)
    input()
    second()
    window.dispatchEvent(new Event("pagehide"))
    view.unmount()
    globalThis.fetch = realFetch
    expect(calls.length).toBe(1)
    const [url, init] = calls[0]
    expect(
      String(url).endsWith("/api/v1/applications/candidatura/active-time"),
    ).toBe(true)
    expect(init.method).toBe("POST")
    expect(init.keepalive).toBe(true)
    expect(init.headers).toEqual({
      Authorization: "Bearer finto",
      "Content-Type": "application/json",
    })
    expect(JSON.parse(init.body as string)).toEqual({
      profile_id: "profilo",
      seconds: 1,
    })
  })
})
