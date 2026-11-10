// Test unitari (bun test) della logica pura delle Impostazioni: niente browser, niente server.
import { describe, expect, test } from "bun:test"

import {
  abbrev,
  alertUnit,
  balanceText,
  unpricedText,
} from "../../src/components/Settings/keysFormat"
import {
  formatNumberInput,
  parseNumberInput,
} from "../../src/components/Settings/numberInput"
import {
  createSaveQueue,
  mergeSettings,
} from "../../src/components/Settings/saveQueue"

const key = (over: Record<string, unknown>) =>
  ({
    kind: "servizio",
    local: false,
    balance: {},
    usage: { month: {}, total: {} },
    ...over,
  }) as never

describe("numeri scritti a mano", () => {
  test("formato italiano e semplice", () => {
    expect(parseNumberInput("1.234,56")).toEqual({ value: 1234.56 })
    expect(parseNumberInput("12,5")).toEqual({ value: 12.5 })
    expect(parseNumberInput("12.5")).toEqual({ value: 12.5 })
    expect(parseNumberInput("1.500")).toEqual({ value: 1500 })
    expect(parseNumberInput(" 80 ")).toEqual({ value: 80 })
  })
  test("vuoto = nessun valore, non un errore", () => {
    expect(parseNumberInput("  ")).toEqual({ value: null })
  })
  test("non valido: errore che dice cosa correggere, mai null", () => {
    for (const bad of ["abc", "1,2,3", "12€", "1.23.4,5", "-"]) {
      const out = parseNumberInput(bad)
      expect("error" in out).toBe(true)
      expect((out as { error: string }).error).toContain("virgola")
    }
  })
  test("il valore salvato si rilegge uguale", () => {
    expect(formatNumberInput(0.5)).toBe("0,5")
    expect(parseNumberInput(formatNumberInput(1234.5))).toEqual({
      value: 1234.5,
    })
    expect(formatNumberInput(null)).toBe("")
  })
})

describe("formati delle chiavi", () => {
  test("999.600 si arrotonda a 1 M, non 1000 k", () => {
    expect(abbrev(999_600)).toBe("1 M")
    expect(abbrev(86_000)).toBe("86 k")
    expect(abbrev(1_200_000)).toBe("1,2 M")
  })
  test("Tavily: rimaste su totale", () => {
    const k = key({
      balance: {
        source: "servizio",
        value: 812,
        limit: 1000,
        unit: "ricerche",
      },
    })
    expect(balanceText(k)?.text).toContain("812 / 1000")
  })
  test("soglia nella valuta del saldo (OpenRouter in dollari)", () => {
    expect(
      alertUnit(
        key({ kind: "ai", balance: { source: "servizio", unit: "USD" } }),
      ),
    ).toBe("$")
    expect(alertUnit(key({ kind: "ai", balance: { source: "stima" } }))).toBe(
      "€",
    )
    expect(alertUnit(key({ balance: {} }))).toBe("crediti")
  })
  test("chiamate senza prezzo: stima incompleta", () => {
    expect(unpricedText(key({ usage: { month: { unpriced_calls: 3 } } }))).toBe(
      "3 chiamate senza prezzo: stima incompleta",
    )
    expect(unpricedText(key({ usage: { month: {} } }))).toBeNull()
  })
})

describe("coda dei salvataggi", () => {
  test("le voci dei dizionari si uniscono", () => {
    const merged = mergeSettings(
      { notify_events: { a: { app: false } }, followup_days: 5 },
      { notify_events: { b: { app: false } } },
    )
    expect(merged).toEqual({
      notify_events: { a: { app: false }, b: { app: false } },
      followup_days: 5,
    })
  })

  test("un salvataggio alla volta; «Salvato» e cache solo a coda vuota", async () => {
    const sent: unknown[] = []
    const states: string[] = []
    const cache: unknown[] = []
    const pending: ((v: unknown) => void)[] = []
    const queue = createSaveQueue({
      send: (body) => {
        sent.push(body)
        return new Promise((resolve) => pending.push(resolve))
      },
      onState: (s) => states.push(s.kind),
      onDone: (data) => cache.push(data),
    })
    queue.push({ notify_events: { a: { app: false } } })
    queue.push({ notify_events: { b: { app: false } } })
    expect(sent).toHaveLength(1) // il secondo aspetta il primo
    pending[0]("vecchia")
    await Promise.resolve()
    await Promise.resolve()
    expect(sent).toHaveLength(2)
    expect(cache).toEqual([]) // la risposta vecchia non tocca la cache
    expect(states).not.toContain("saved")
    pending[1]("nuova")
    await Promise.resolve()
    await Promise.resolve()
    expect(cache).toEqual(["nuova"])
    expect(states.at(-1)).toBe("saved")
  })

  test("un errore mostra il motivo e «Riprova» rimanda la voce fallita", async () => {
    const states: { kind: string; retry?: () => void }[] = []
    let fail = true
    const sent: unknown[] = []
    const queue = createSaveQueue({
      send: (body) => {
        sent.push(body)
        return fail ? Promise.reject(new Error("giù")) : Promise.resolve("ok")
      },
      onState: (s) => states.push(s as never),
      onDone: () => {},
      reason: () => "Connessione non riuscita",
    })
    queue.push({ followup_days: 7 })
    for (let i = 0; i < 4; i++) await Promise.resolve()
    const last = states.at(-1)
    expect(last?.kind).toBe("error")
    fail = false
    last?.retry?.()
    for (let i = 0; i < 4; i++) await Promise.resolve()
    expect(sent).toEqual([{ followup_days: 7 }, { followup_days: 7 }])
    expect(states.at(-1)?.kind).toBe("saved")
  })
})
