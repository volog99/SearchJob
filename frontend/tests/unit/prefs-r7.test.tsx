// R7: guardie sul codice delle Preferenze e del Profilo che nessun E2E vede (errori R7-4 e R7-7).
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"

const SRC = join(import.meta.dir, "../../src")
const source = (path: string) => readFileSync(join(SRC, path), "utf8")

describe("Preferenze: campi che non perdono ciò che l'utente ha scritto", () => {
  test("l'elenco a virgole ha una chiave legata al valore caricato (preferenze in ritardo)", () => {
    const work = source("components/Preferences/WorkPlaceSection.tsx")
    expect(work).toMatch(/key=\{value\.join\(", "\)\}\s*\n\s*defaultValue=/)
  })
  test("la valuta è un menu: nessun campo di testo legato al valore filtrato", () => {
    const currency = source("components/Preferences/CurrencyField.tsx")
    expect(currency).toContain('<select\n          id="valuta"')
    expect(currency).not.toContain("<Input")
  })
})
