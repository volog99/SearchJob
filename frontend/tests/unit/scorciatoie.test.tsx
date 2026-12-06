// Scorciatoie e palette (T6, spec §5.1): «g» poi una lettera, mai mentre si scrive, interruttore salvato.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import {
  GO,
  goTarget,
  isTypingTarget,
  setShortcutsEnabled,
  shortcutsEnabled,
} from "../../src/lib/shortcuts"
import { registerDom, unregisterDom } from "./dom"

describe("goTarget", () => {
  test("g a → Annunci, g c → Candidature, g p → Profilo", () => {
    expect(goTarget("a")).toBe("/annunci")
    expect(goTarget("c")).toBe("/candidature")
    expect(goTarget("p")).toBe("/profilo")
  })
  test("lettera senza pagina: nulla", () => {
    expect(goTarget("q")).toBeNull()
  })
  test("le pagine hanno l'ordine del menu laterale", () => {
    expect(Object.values(GO).map((g) => g.label)).toEqual([
      "Pannello",
      "Annunci",
      "Aziende",
      "Candidature",
      "Contatti",
      "CV",
      "Profilo",
      "Preferenze",
      "Obblighi",
      "Impostazioni",
    ])
  })
  test("ogni scorciatoia ha una pagina e un nome", () => {
    for (const [, item] of Object.entries(GO)) {
      expect(item.path.startsWith("/")).toBe(true)
      expect(item.label.length).toBeGreaterThan(0)
    }
  })
})

describe("isTypingTarget e interruttore", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("campi, aree di testo e contenuti modificabili bloccano le scorciatoie", () => {
    const input = document.createElement("input")
    const area = document.createElement("textarea")
    const editable = document.createElement("div")
    editable.setAttribute("contenteditable", "true")
    const button = document.createElement("button")
    expect(isTypingTarget(input)).toBe(true)
    expect(isTypingTarget(area)).toBe(true)
    expect(isTypingTarget(editable)).toBe(true)
    expect(isTypingTarget(button)).toBe(false)
    expect(isTypingTarget(null)).toBe(false)
  })

  test("accese di serie; spente restano spente", () => {
    localStorage.clear()
    expect(shortcutsEnabled()).toBe(true)
    setShortcutsEnabled(false)
    expect(shortcutsEnabled()).toBe(false)
    setShortcutsEnabled(true)
    expect(shortcutsEnabled()).toBe(true)
  })
})
