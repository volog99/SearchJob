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
})
