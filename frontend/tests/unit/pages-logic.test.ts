// Test unitari (bun test) dei difetti trovati nella prova guidata della Fase 7: logica pura delle pagine.
import { describe, expect, test } from "bun:test"

import type { KeyOut } from "../../src/client"
import { isFinishedRun } from "../../src/components/Jobs/searchRun"
import { completenessLinks } from "../../src/components/Profile/completenessLinks"
import { groupKeys } from "../../src/components/Settings/keysFormat"
import { typedNumber } from "../../src/components/Settings/numberInput"

const key = (id: string, group: string) => ({ id, group }) as KeyOut

describe("chiavi raggruppate", () => {
  test("i codici del server (ai, annunci, aziende) diventano i titoli dei gruppi", () => {
    const groups = groupKeys([
      key("1", "aziende"),
      key("2", "ai"),
      key("3", "annunci"),
    ])
    expect(groups.map((g) => g.title)).toEqual([
      "Provider AI",
      "Annunci e ricerca web",
      "Aziende e reputazione",
    ])
    expect(groups[0].rows.map((k) => k.id)).toEqual(["2"])
  })

  test("un gruppo sconosciuto non fa sparire la chiave", () => {
    const groups = groupKeys([key("9", "nuovo")])
    expect(groups).toHaveLength(1)
    expect(groups[0].rows[0].id).toBe("9")
  })

  test("nessuna chiave = nessun gruppo", () => {
    expect(groupKeys([])).toEqual([])
  })
})

describe("numero scritto in un campo", () => {
  test("vuoto = nessun limite", () => {
    expect(typedNumber("", 1400)).toBeNull()
  })
  test("formato italiano", () => {
    expect(typedNumber("1.400,50", null)).toBe(1400.5)
  })
  test("testo non valido: resta il valore di prima, mai NaN", () => {
    expect(typedNumber("1400,", 1400)).toBe(1400)
    expect(typedNumber("abc", null)).toBeNull()
  })
})

describe("riepilogo dell'ultima ricerca", () => {
  test("senza ricerche non si mostra", () => {
    expect(isFinishedRun(null)).toBe(false)
    expect(isFinishedRun(undefined)).toBe(false)
    expect(isFinishedRun({})).toBe(false)
  })
  test("in corso non si mostra, finita sì", () => {
    expect(isFinishedRun({ status: "in_corso" })).toBe(false)
    expect(isFinishedRun({ status: "completata" })).toBe(true)
  })
})

describe("link dell'avviso di completezza", () => {
  const PREFS = {
    to: "/preferenze",
    search: {},
    label: "Completa le preferenze",
  }
  const PROFILE = { to: "/profilo", search: {}, label: "Completa il profilo" }
  const missing = [
    { link: "/profilo" },
    { link: "/preferenze" },
    { link: "/profilo" },
  ]
  test("niente link alla pagina in cui si è già", () => {
    expect(completenessLinks(missing, "/profilo")).toEqual([PREFS])
  })
  test("altrove tutti i link, senza doppioni", () => {
    expect(completenessLinks(missing, "/annunci")).toEqual([PROFILE, PREFS])
  })
  test("link sconosciuti o assenti ignorati", () => {
    expect(completenessLinks([{ link: "/boh" }, {}], "/annunci")).toEqual([])
    expect(completenessLinks(undefined, "/annunci")).toEqual([])
  })
})
