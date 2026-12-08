// Scheda «Andamento» in Statistiche (spec funzioni §2.9): differenze con il segno e motivi di fermata in italiano.

import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"

import { delta, STOP_LABELS } from "../../src/components/Insights/andamentoText"

describe("testi dell'andamento", () => {
  test("la differenza ha freccia e segno", () => {
    expect(delta(5, 2)).toBe("↑ +3")
    expect(delta(1, 4)).toBe("↓ −3")
    expect(delta(0, 0)).toBe("= 0")
  })

  test("ogni codice di fermata ha il suo nome", () => {
    const stops = readFileSync(
      new URL(
        "../../../backend/searchjob/applications/stops.py",
        import.meta.url,
      ),
      "utf-8",
    )
    const list = stops.slice(stops.indexOf("StopCode = Literal["))
    const codes = [
      ...list.slice(0, list.indexOf("]")).matchAll(/"([a-z_]+)"/g),
    ].map((m) => m[1])
    expect(codes.length).toBeGreaterThan(10)
    expect(codes.filter((c) => !STOP_LABELS[c])).toEqual([])
  })
})
