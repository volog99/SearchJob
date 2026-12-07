// «Da solo» invia senza chiedere (decisione del capo del 07/12/2026): testo chiaro, voto e tetto obbligatori.
import { describe, expect, test } from "bun:test"

import { CANDIDATURE_FIELDS } from "../../src/components/Settings/fields/candidature"
import { autoApplyLock } from "../../src/components/Settings/SettingsGroup"

const field = (key: string) => CANDIDATURE_FIELDS.find((f) => f.key === key)

describe("Da solo nelle impostazioni", () => {
  test("l'interruttore dice che invia senza chiedere ed è spento di serie", () => {
    const f = field("auto_apply")
    expect(f?.label).toBe("Invia senza chiedere")
    expect(f?.help).toContain("INVIA da solo")
    expect(f?.help).toContain("documento di riconoscimento")
    expect(f?.recommended).toBe(false)
  })
  test("voto minimo e tetto sono obbligatori, con valori di serie prudenti", () => {
    expect(field("auto_apply_min_vote")).toMatchObject({
      required: true,
      recommended: 8,
    })
    expect(field("auto_apply_daily_cap")).toMatchObject({
      required: true,
      recommended: 2,
    })
  })
  test("l'interruttore non si accende se manca il voto o il tetto", () => {
    expect(
      autoApplyLock({ auto_apply_min_vote: 8, auto_apply_daily_cap: 2 }),
    ).toBe(null)
    expect(
      autoApplyLock({ auto_apply_min_vote: null, auto_apply_daily_cap: 2 }),
    ).not.toBe(null)
    expect(autoApplyLock({ auto_apply_min_vote: 8 })).not.toBe(null)
  })
})
