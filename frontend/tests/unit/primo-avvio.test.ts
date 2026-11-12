// F5: il primo avvio non si interrompe se, a metà, la cassaforte risulta già creata (cambio di scheda).
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"

import {
  endOnboarding,
  isOnboarding,
  startOnboarding,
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
