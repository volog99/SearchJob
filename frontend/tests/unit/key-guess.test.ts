// Test unitari (bun test) del riconoscimento del tipo di chiave (spec Verifica chiavi §5).
import { describe, expect, test } from "bun:test"

import { cleanKey, guessServices } from "../../src/components/Settings/keyGuess"

describe("tipo di chiave dal prefisso", () => {
  test("pulizia di spazi, a capo e virgolette ai lati", () => {
    expect(cleanKey("  'sk-or-v1-abc'\n")).toBe("sk-or-v1-abc")
    expect(cleanKey('"tvly-123"')).toBe("tvly-123")
  })
  test("un servizio per prefisso, nell'ordine giusto", () => {
    expect(guessServices("sk-ant-api03-xyz")).toEqual(["anthropic"])
    expect(guessServices(`sk-or-v1-${"a".repeat(64)}`)).toEqual(["openrouter"])
    expect(guessServices("sk-proj-abc")).toEqual(["openai"])
    expect(guessServices("tvly-dev-abc")).toEqual(["tavily"])
    expect(guessServices(`AIza${"x".repeat(35)}`)).toEqual([
      "gemini",
      "google_places",
    ])
  })
  test("prefisso sconosciuto: nessun suggerimento", () => {
    expect(guessServices("abc123")).toEqual([])
    expect(guessServices("")).toEqual([])
  })
})
