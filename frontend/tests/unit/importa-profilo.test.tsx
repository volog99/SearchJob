// Importazione da LinkedIn o Europass (T13): voci spuntate all'apertura, conferma per sostituire, testo delle voci.
import { describe, expect, test } from "bun:test"

import type { ImportPreviewItem } from "../../src/client"
import {
  choicesFrom,
  defaultChosen,
  itemText,
} from "../../src/components/Profile/ImportDialog"

const items: ImportPreviewItem[] = [
  { path: "skills", value: { name: "Muletto" }, status: "doppione" },
  {
    path: "work",
    value: { name: "Logistica Finta Srl", position: "Capo magazzino" },
    status: "conflitto",
    current: { name: "Logistica Finta Srl", position: "Operaio" },
  },
  { path: "skills", value: { name: "Gestione magazzino" }, status: "nuovo" },
]

describe("anteprima dell'importazione", () => {
  test("all'apertura solo le voci nuove sono spuntate", () => {
    expect([...defaultChosen(items)]).toEqual([2])
    expect(defaultChosen([]).size).toBe(0)
  })

  test("un conflitto entra solo se spuntato, e allora sostituisce", () => {
    expect(choicesFrom(items, defaultChosen(items))).toEqual([
      { path: "skills", value: { name: "Gestione magazzino" }, replace: false },
    ])
    const all = choicesFrom(items, new Set([0, 1, 2]))
    expect(all.map((c) => c.replace)).toEqual([true, false]) // il doppione non parte mai
  })

  test("testo delle voci: elenchi, indirizzo e campi vuoti", () => {
    expect(itemText({ categorie: ["B", "AM"] })).toBe("B, AM")
    expect(
      itemText({ location: { city: "Milano", postalCode: "20100" } }, "basics"),
    ).toBe("Indirizzo: Milano, 20100")
    expect(itemText({ email: "" }, "basics")).toBe("")
    expect(itemText({ name: "Ditta Finta", endDate: null }, "work")).toBe(
      "Ditta Finta",
    )
    expect(itemText({ name: "Mario Rossi" }, "basics")).toBe(
      "Nome: Mario Rossi",
    )
  })
})
