// Rinvii dei vecchi indirizzi di Impostazioni (R9c, parte 2): ognuno porta a una sezione che esiste.
import { describe, expect, test } from "bun:test"

import {
  legacyTarget,
  SECTIONS,
  sectionOf,
} from "../../src/components/Settings/settingsSectionList"

describe("vecchi indirizzi di Impostazioni", () => {
  test("chiavi: AI, ma con ?servizio= restano dove si aggiungono le chiavi delle fonti", () => {
    expect(legacyTarget("chiavi")).toBe("ai")
    expect(legacyTarget("chiavi", "adzuna")).toBe("sistema")
  })
  test("connettori e posta portano a Collegamenti", () => {
    for (const id of ["connettori", "mail", "posta"])
      expect(legacyTarget(id)).toBe("collegamenti")
  })
  test("ruoli e modelli portano a Intelligenza artificiale", () => {
    expect(legacyTarget("ruoli")).toBe("ai")
    expect(legacyTarget("modelli")).toBe("ai")
  })
  test("ogni rinvio punta a una sezione che esiste", () => {
    for (const id of [
      "chiavi",
      "ruoli",
      "modelli",
      "fonti",
      "privacy",
      "manutenzione",
      "aggiornamenti",
    ]) {
      const t = legacyTarget(id)
      expect(t && t !== "collegamenti" ? sectionOf(t) : true).toBeTruthy()
    }
  })
  test("le sezioni vere non sono rinvii e un indirizzo ignoto resta sconosciuto", () => {
    for (const s of SECTIONS) expect(legacyTarget(s.id)).toBeNull()
    expect(legacyTarget("inesistente")).toBeNull()
    for (const proto of ["constructor", "toString", "__proto__"])
      expect(legacyTarget(proto)).toBeNull() // niente chiavi del prototipo
  })
})
