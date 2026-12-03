// Ruoli vicini e revisione di LinkedIn (T14): mansioni aggiunte senza doppioni, competenze incollate, testi da copiare.
import { describe, expect, test } from "bun:test"

import {
  copyText,
  parseSkills,
  toCheckText,
} from "../../src/components/Profile/LinkedInReview"
import { addRole, isWanted } from "../../src/components/Profile/RelatedRoles"

describe("ruoli vicini", () => {
  test("«Aggiungi alla ricerca» mette il ruolo in fondo alle mansioni, una volta sola", () => {
    const prefs = { roles_wanted: ["Magazziniere"], salary_min: 1200 }
    expect(addRole(prefs, "carrellista")).toEqual({
      roles_wanted: ["Magazziniere", "carrellista"],
      salary_min: 1200,
    })
    expect(addRole(prefs, " magazziniere ").roles_wanted).toEqual([
      "Magazziniere",
    ])
    expect(isWanted(prefs, "MAGAZZINIERE")).toBe(true)
  })

  test("preferenze vuote: nulla si rompe", () => {
    expect(addRole(undefined, "carrellista")).toEqual({
      roles_wanted: ["carrellista"],
    })
    expect(addRole({}, "cuoco").roles_wanted).toEqual(["cuoco"])
    expect(isWanted(undefined, "cuoco")).toBe(false)
  })
})

describe("revisione di LinkedIn", () => {
  test("competenze incollate: righe, virgole e punti, senza doppioni né vuoti", () => {
    expect(
      parseSkills("Logistica\nMuletto, logistica · Excel\n\n  ;SAP"),
    ).toEqual(["Logistica", "Muletto", "Excel", "SAP"])
    expect(parseSkills("")).toEqual([])
  })

  test("testo da copiare: competenze una per riga, campi mancanti vuoti", () => {
    const p = {
      ruolo: "Carrellista",
      titolo: "Carrellista",
      competenze: ["A", "B"],
    }
    expect(copyText(p, "competenze")).toBe("A\nB")
    expect(copyText(p, "titolo")).toBe("Carrellista")
    expect(copyText(p, "informazioni")).toBe("")
  })

  test("un'azienda che non risulta dal profilo non passa senza avviso", () => {
    const p = { ruolo: "Carrellista", da_verificare: ["Amazon Italia"] }
    expect(toCheckText(p)).toBe(
      "Da verificare prima di copiare: «Amazon Italia» non risulta dal tuo profilo. Toglilo se non è vero.",
    )
    expect(
      toCheckText({ ruolo: "Carrellista", da_verificare: ["A", "B"] }),
    ).toContain("non risultano")
    expect(toCheckText({ ruolo: "Carrellista" })).toBe("")
  })
})
