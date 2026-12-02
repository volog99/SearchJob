// Velocità (T4, P3–P5): riletture solo durante un'attività, barra in alto solo per i caricamenti visibili,
// ricerca con attesa.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { QueryClient } from "@tanstack/react-query"

import { isForegroundFetch } from "../../src/components/Common/GlobalProgress"
import { pollWhileBusy } from "../../src/components/Tasks/useActiveTasks"
import { useDebounced } from "../../src/hooks/useDebounced"
import { fakeClock, mount, registerDom, unregisterDom } from "./dom"

describe("pollWhileBusy", () => {
  test("con un'attività in corso rilegge all'intervallo dato", () => {
    expect(pollWhileBusy(true, 5000)).toBe(5000)
  })
  test("senza attività non rilegge", () => {
    expect(pollWhileBusy(false, 5000)).toBe(false)
  })
})

describe("isForegroundFetch", () => {
  test("solo le query senza dati a schermo accendono la barra", () => {
    const qc = new QueryClient()
    qc.setQueryData(["con-dati"], [1])
    const empty = qc.getQueryCache().build(qc, { queryKey: ["vuota"] })
    const withData = qc.getQueryCache().find({ queryKey: ["con-dati"] })!
    expect(isForegroundFetch(withData)).toBe(false)
    expect(isForegroundFetch(empty as unknown as typeof withData)).toBe(true)
  })
})

let seen = ""
function Probe({ v }: { v: string }) {
  seen = useDebounced(v, 250)
  return null
}

describe("useDebounced", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("il valore cambia solo dopo l'attesa", async () => {
    const clock = fakeClock()
    const view = mount(<Probe v="a" />)
    expect(seen).toBe("a")
    view.rerender(<Probe v="ab" />)
    expect(seen).toBe("a")
    clock.advance(250)
    expect(seen).toBe("ab")
    view.unmount()
    clock.restore()
  })
})
