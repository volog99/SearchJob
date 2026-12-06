// F5: il primo avvio non si interrompe se, a metà, la cassaforte risulta già creata (cambio di scheda).
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"

import {
  basicsBody,
  createFirstProfile,
  endOnboarding,
  isOnboarding,
  readFormStart,
  startOnboarding,
  stepOrder,
  vaultView,
} from "../../src/components/Onboarding/onboardingState"

const admin = { is_superuser: true }
const ready = { initialized: true, unlocked: true }

describe("giro iniziale", () => {
  test("a giro iniziato resta il wizard anche se la cassaforte è pronta o la rilettura fallisce", () => {
    startOnboarding()
    expect(isOnboarding()).toBe(true)
    expect(vaultView({ data: ready, user: admin })).toBe("wizard")
    expect(vaultView({ data: ready, isError: true, user: admin })).toBe(
      "wizard",
    )
    endOnboarding()
    expect(vaultView({ data: ready, user: admin })).toBe("app")
  })

  test("le altre strade non cambiano", () => {
    endOnboarding()
    expect(vaultView({ isError: true })).toBe("error")
    expect(vaultView({})).toBe("loading")
    expect(vaultView({ data: { initialized: false } })).toBe("loading")
    expect(vaultView({ data: { initialized: false }, user: admin })).toBe(
      "wizard",
    )
    expect(
      vaultView({
        data: { initialized: false },
        user: { is_superuser: false },
      }),
    ).toBe("wait")
    expect(vaultView({ data: { initialized: true }, user: admin })).toBe(
      "unlock",
    )
  })
})

test("la guardia e il wizard usano lo stato del giro", () => {
  const src = (p: string) =>
    readFileSync(join(import.meta.dir, "../../src", p), "utf8")
  expect(src("components/Common/VaultGate.tsx").includes("vaultView(")).toBe(
    true,
  )
  const wizard = src("components/Onboarding/Wizard.tsx")
  expect(
    wizard.includes("startOnboarding") && wizard.includes("endOnboarding()"),
  ).toBe(true)
})

describe("giro iniziale senza master password (spec 2026-11-12)", () => {
  test("cassaforte già aperta da sola ma giro non fatto: il wizard", () => {
    expect(
      vaultView({
        data: { initialized: true, unlocked: true },
        user: { is_superuser: true },
        firstRun: true,
      }),
    ).toBe("wizard")
  })
  test("giro già fatto: l'app", () => {
    expect(
      vaultView({
        data: { initialized: true, unlocked: true },
        user: { is_superuser: true },
        firstRun: false,
      }),
    ).toBe("app")
  })
})

describe("primo avvio in 4 passi (R7b, C8)", () => {
  test("il CV viene per primo, poi l'AI, poi i dati letti, poi cosa cerchi", () => {
    expect(stepOrder({ vaultReady: true, withChoice: false })).toEqual([
      "cv",
      "ai",
      "data",
      "wishes",
    ])
  })
  test("la scelta del modello e la password si aggiungono solo se servono", () => {
    expect(stepOrder({ vaultReady: false, withChoice: true })).toEqual([
      "vault",
      "cv",
      "ai",
      "choice",
      "data",
      "wishes",
    ])
  })
})

describe("dati letti dal CV (R7b)", () => {
  test("il modulo parte dai dati letti, un dato mancante resta vuoto", () => {
    expect(
      readFormStart({
        name: "Marco Bianchi",
        email: null,
        phone: "333 000 0000",
      }),
    ).toEqual({
      name: "Marco Bianchi",
      email: "",
      phone: "333 000 0000",
      read: ["name", "phone"],
    })
    expect(readFormStart(undefined)).toEqual({
      name: "",
      email: "",
      phone: "",
      read: [],
    })
  })
  test("si salvano solo i campi scritti, spazi tolti", () => {
    expect(basicsBody({ name: " Marco ", email: "", phone: " 333 " })).toEqual({
      name: "Marco",
      phone: "333",
    })
    expect(basicsBody({ name: "", email: "", phone: "" })).toEqual({})
  })
})

describe("profilo provvisorio del primo avvio (R7b)", () => {
  test("se il nome c'è già prova «Il mio profilo 2» e così via, senza riusare quello di un altro giro", async () => {
    const tried: string[] = []
    const id = await createFirstProfile(async (name) => {
      tried.push(name)
      if (tried.length < 3) throw new Error("409")
      return "id-3"
    })
    expect(id).toBe("id-3")
    expect(tried).toEqual([
      "Il mio profilo",
      "Il mio profilo 2",
      "Il mio profilo 3",
    ])
  })
  test("dopo troppi tentativi si arrende con l'ultimo errore", async () => {
    await expect(
      createFirstProfile(async () => {
        throw new Error("sempre no")
      }),
    ).rejects.toThrow("sempre no")
  })
})
