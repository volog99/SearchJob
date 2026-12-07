// Scheda compilata a mano (spec 2026-11-10 §1): campi dei moduli, valori vuoti, link della completezza.
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"

import { completenessLinks } from "../../src/components/Profile/completenessLinks"
import {
  BASICS_FIELDS,
  basicsPayload,
  editTarget,
  FIELDS,
  inputType,
  isEmptyItem,
  itemBefore,
  LIST_SECTIONS,
  MANUAL_CHOICES,
  manualKey,
  schemaFor,
  showUseProfileName,
  toFormValues,
  toPayload,
} from "../../src/components/Profile/sheetFields"

const SRC = join(import.meta.dir, "../../src")
const source = (path: string) => readFileSync(join(SRC, path), "utf8")

describe("campi dei moduli", () => {
  test("ogni sezione a elenco ha i suoi campi, con etichette in italiano", () => {
    expect(LIST_SECTIONS).toEqual([
      "work",
      "education",
      "skills",
      "languages",
      "certificates",
      "patenti",
      "attestati",
      "albi",
    ])
    expect(FIELDS.albi.map((f) => f.name)).toEqual([
      "nome",
      "provincia",
      "numero",
    ])
    for (const section of LIST_SECTIONS)
      expect(FIELDS[section].length).toBeGreaterThan(0)
    expect(FIELDS.work.map((f) => f.label)).toContain("Lavoro qui ancora")
    expect(FIELDS.languages.find((f) => f.name === "fluency")?.options).toEqual(
      ["A1", "A2", "B1", "B2", "C1", "C2", "Madrelingua"],
    )
    expect(FIELDS.patenti.find((f) => f.name === "categorie")?.options).toEqual(
      [
        "AM",
        "A1",
        "A2",
        "A",
        "B1",
        "B",
        "BE",
        "C1",
        "C1E",
        "C",
        "CE",
        "D1",
        "D1E",
        "D",
        "DE",
      ],
    )
    expect(BASICS_FIELDS.map((f) => f.label)).toContain("Nome e cognome")
  })

  test("esperienza con due punti e «Lavoro qui ancora»", () => {
    const values = toFormValues(FIELDS.work, {})
    expect(values.highlights).toEqual([])
    const payload = toPayload(FIELDS.work, {
      ...values,
      name: " Alfa Srl ",
      position: "Magazziniere",
      startDate: "2022-03",
      endDate: "2024-01",
      current: true,
      highlights: [{ text: " Carico " }, { text: "" }, { text: "Inventario" }],
    })
    expect(payload).toMatchObject({
      name: "Alfa Srl",
      startDate: "2022-03",
      endDate: null,
      highlights: ["Carico", "Inventario"],
    })
    expect(payload).not.toHaveProperty("current")
  })

  test("una voce salvata torna nel modulo e «oggi» accende «Lavoro qui ancora»", () => {
    const item = {
      name: "Alfa",
      startDate: "2022-03",
      highlights: ["Carico"],
      source: { manual: true },
    }
    const values = toFormValues(FIELDS.work, item)
    expect(values.current).toBe(true)
    expect(values.highlights).toEqual([{ text: "Carico" }])
    expect(itemBefore(item)).toEqual({
      name: "Alfa",
      startDate: "2022-03",
      highlights: ["Carico"],
    })
  })

  test("patenti con caselle e CQC; voce tutta vuota", () => {
    const values = toFormValues(FIELDS.patenti, {})
    expect(isEmptyItem(toPayload(FIELDS.patenti, values))).toBe(true)
    const payload = toPayload(FIELDS.patenti, {
      ...values,
      categorie: ["B", "C"],
      cqc: true,
    })
    expect(payload).toMatchObject({ categorie: ["B", "C"], cqc: true })
    expect(isEmptyItem(payload)).toBe(false)
  })

  test("limiti e messaggi come sul server", () => {
    const work = schemaFor(FIELDS.work)
    const ok = toFormValues(FIELDS.work, { name: "A" })
    expect(work.safeParse(ok).success).toBe(true)
    const long = work.safeParse({ ...ok, name: "x".repeat(201) })
    expect(long.error?.issues[0].message).toBe(
      "Testo troppo lungo (massimo 200 caratteri)",
    )
    expect(work.safeParse({ ...ok, summary: "x".repeat(2000) }).success).toBe(
      true,
    )
    const points = Array.from({ length: 31 }, (_, i) => ({ text: `p${i}` }))
    expect(work.safeParse({ ...ok, highlights: points }).success).toBe(false)
    const basics = schemaFor(BASICS_FIELDS)
    const empty = toFormValues(BASICS_FIELDS, {})
    expect(basics.safeParse(empty).success).toBe(true)
    expect(
      basics.safeParse({ ...empty, email: "mario@" }).error?.issues[0].message,
    ).toBe("Controlla l'email (esempio: nome@dominio.it)")
  })

  test("date non nel formato del selettore restano testo (nessun dato perso)", () => {
    expect(inputType("month", "")).toBe("month")
    expect(inputType("month", "2022-03")).toBe("month")
    expect(inputType("month", "2022")).toBe("text")
    expect(inputType("date", "12/05/1990")).toBe("text")
    expect(inputType("text", "x")).toBe("text")
  })

  test("lingua con un livello fuori elenco: il valore resta tra le scelte", () => {
    const values = toFormValues(FIELDS.languages, { fluency: "Buono" })
    expect(values.fluency).toBe("Buono")
  })
})

describe("dati personali", () => {
  test("vuoti = null, comune dentro location", () => {
    const values = toFormValues(BASICS_FIELDS, {
      name: "Mario",
      location: { city: "Bergamo" },
    })
    expect(values.city).toBe("Bergamo")
    expect(basicsPayload({ ...values, name: "  ", phone: " 333 " })).toEqual({
      name: null,
      label: null,
      email: null,
      phone: "333",
      summary: null,
      birthDate: null,
      citizenship: null,
      location: { city: "Bergamo" },
    })
    expect(
      basicsPayload({ ...values, citizenship: " Italiana " }).citizenship,
    ).toBe("Italiana")
    expect(manualKey("city")).toBe("location.city")
    expect(manualKey("name")).toBe("name")
  })

  test("«Usa il nome del profilo» solo con il nome vuoto", () => {
    expect(showUseProfileName("", "Magazziniere")).toBe(true)
    expect(showUseProfileName("  ", "Magazziniere")).toBe(true)
    expect(showUseProfileName("Mario", "Magazziniere")).toBe(false)
    expect(showUseProfileName("", "")).toBe(false)
    expect(showUseProfileName(undefined, undefined)).toBe(false)
  })
})

describe("aperture del modulo", () => {
  test("?modifica= apre il modulo giusto, valori inventati ignorati", () => {
    expect(editTarget("basics")).toEqual({ kind: "basics" })
    expect(editTarget("disponibilita")).toEqual({ kind: "disponibilita" })
    expect(editTarget("work")).toEqual({ kind: "item", section: "work" })
    expect(editTarget("segreti")).toBeNull()
    expect(editTarget(undefined)).toBeNull()
  })

  test("«Inserisci i dati a mano»: sette scelte, ognuna apre un modulo", () => {
    expect(MANUAL_CHOICES.map((c) => c.label)).toEqual([
      "Esperienza",
      "Studi",
      "Attestato",
      "Patente",
      "Lingua",
      "Certificato",
      "Dati personali",
    ])
    for (const c of MANUAL_CHOICES) expect(editTarget(c.key)).not.toBeNull()
  })

  test("i link della completezza portano a /profilo con ?modifica=", () => {
    const links = completenessLinks(
      [
        { link: "/preferenze" },
        { link: "/profilo?modifica=basics" },
        { link: "/profilo?modifica=work" },
      ],
      "/annunci",
    )
    expect(links).toEqual([
      { to: "/preferenze", search: {}, label: "Completa le preferenze" },
      {
        to: "/profilo",
        search: { modifica: "basics" },
        label: "Completa il profilo",
      },
    ])
    expect(
      completenessLinks([{ link: "/profilo?modifica=work" }], "/profilo"),
    ).toEqual([
      {
        to: "/profilo",
        search: { modifica: "work" },
        label: "Completa il profilo",
      },
    ])
    expect(completenessLinks(null, "/")).toEqual([])
  })

  test("la procedura guidata invia il nome e cognome nella scheda", () => {
    // dal giro in 4 passi (R7b) il nome si scrive nei dati letti, «inserito a mano»: scheda e nome del profilo
    const data = source("components/Onboarding/DataStep.tsx")
    expect(data).toContain('section: "basics"')
    expect(data).toContain("updateProfile")
    expect(source("routes/_layout/profilo.tsx")).toContain("full_name")
  })

  test("al telefono il modulo è a tutto schermo; l'Archivio usa needs_manual", () => {
    expect(source("components/Profile/SheetDialog.tsx")).toContain(
      "max-sm:h-dvh",
    )
    const archive = source("components/Profile/Archive.tsx")
    expect(archive).toContain("needs_manual")
    expect(archive).toContain("Inserisci i dati a mano")
    expect(archive).not.toContain("installa Tesseract")
  })
})
