// Finestra «Gestisci profili» (spec 2026-11-10 §2): nomi, conferma, riepilogo, profilo attivo dopo l'eliminazione.
import { describe, expect, test } from "bun:test"
import { readdirSync, readFileSync, statSync } from "node:fs"
import { join } from "node:path"
import { renderToStaticMarkup } from "react-dom/server"
import { ProfileSelect } from "../../src/components/Common/ProfileSelect"
import {
  confirmMatches,
  deleteHint,
  MANAGE,
  nameError,
  nextActive,
  profileLabel,
  summaryText,
} from "../../src/components/Common/profileManage"

const SRC = join(import.meta.dir, "../../src")
const profiles = [
  { id: "a", name: "Magazzino" },
  { id: "b", name: "  Estate " },
  { id: "c", name: null },
]

function* sources(dir: string): Generator<string> {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) yield* sources(path)
    else if (/\.tsx?$/.test(name)) yield path
  }
}

describe("nomi dei profili", () => {
  test("nome vuoto o solo spazi: «Profilo senza nome»", () => {
    expect(profileLabel({ name: null })).toBe("Profilo senza nome")
    expect(profileLabel({ name: "   " })).toBe("Profilo senza nome")
    expect(profileLabel({ name: " Estate " })).toBe("Estate")
  })

  test("nome vuoto rifiutato, doppio rifiutato senza distinguere maiuscole", () => {
    expect(nameError("", profiles)).toBe("Scrivi un nome")
    expect(nameError("   ", profiles)).toBe("Scrivi un nome")
    expect(nameError(" magazzino ", profiles)).toBe(
      "Hai già un profilo con questo nome",
    )
    expect(nameError("ESTATE", profiles)).toBe(
      "Hai già un profilo con questo nome",
    )
    expect(nameError("Inverno", profiles)).toBeNull()
  })

  test("rinomina: il nome del profilo stesso è ammesso", () => {
    expect(nameError("MAGAZZINO", profiles, "a")).toBeNull()
    expect(nameError("x".repeat(121), profiles)).toBe(
      "Al massimo 120 caratteri",
    )
  })
})

describe("conferma dell'eliminazione", () => {
  test("spazi ai lati e maiuscole ignorati", () => {
    expect(confirmMatches("  magazzino ", { name: "Magazzino" })).toBe(true)
    expect(confirmMatches("Magazz", { name: "Magazzino" })).toBe(false)
    expect(confirmMatches("", { name: "Magazzino" })).toBe(false)
  })

  test("profilo senza nome: si scrive «Profilo senza nome»", () => {
    expect(confirmMatches("profilo senza nome", { name: "" })).toBe(true)
    expect(confirmMatches("", { name: "" })).toBe(false)
  })

  test("l'unico profilo non si elimina, con la spiegazione", () => {
    expect(deleteHint(1)).toBe("È il tuo unico profilo: non si può eliminare")
    expect(deleteHint(2)).toBeNull()
  })
})

describe("riepilogo di ciò che si perde", () => {
  test("conteggi a zero nascosti, singolare e plurale", () => {
    expect(
      summaryText({ jobs: 12, applications: 1, documents: 0, contacts: 4 }),
    ).toBe("Si perdono per sempre: 12 annunci, 1 candidatura, 4 contatti.")
    expect(
      summaryText({ jobs: 1, applications: 3, documents: 1, contacts: 1 }),
    ).toBe(
      "Si perdono per sempre: 1 annuncio, 3 candidature, 1 documento, 1 contatto.",
    )
  })

  test("tutto a zero: il profilo è vuoto", () => {
    expect(
      summaryText({ jobs: 0, applications: 0, documents: 0, contacts: 0 }),
    ).toBe("Il profilo è vuoto: non si perde nessun dato.")
  })
})

describe("profilo attivo dopo l'eliminazione", () => {
  test("eliminando l'attivo si passa al primo rimasto", () => {
    expect(nextActive(profiles, "a", "a")).toBe("b")
    expect(nextActive(profiles, "b", "b")).toBe("a")
  })

  test("eliminando un altro profilo l'attivo non cambia", () => {
    expect(nextActive(profiles, "c", "a")).toBeNull()
  })
})

describe("selettore", () => {
  test("l'ultima voce è «Gestisci profili…», niente «Nuovo profilo»", () => {
    const html = renderToStaticMarkup(
      <ProfileSelect profiles={profiles} activeId="a" onChange={() => {}} />,
    )
    expect(html).toContain(
      `<option value="${MANAGE}">Gestisci profili…</option>`,
    )
    expect(html).not.toContain("Nuovo profilo")
  })

  test("nessun window.prompt nel codice", () => {
    const found = [...sources(SRC)].filter((f) =>
      /window\.prompt\s*\(/.test(readFileSync(f, "utf8")),
    )
    expect(found).toEqual([])
  })
})

describe("finestra «Gestisci profili» sul telefono", () => {
  test("i nomi vanno a capo, mai tagliati con i puntini", () => {
    const src = readFileSync(
      join(SRC, "components/Common/ManageProfilesDialog.tsx"),
      "utf8",
    )
    expect(src).not.toContain("truncate")
    expect(src).toContain("break-words")
  })
})
