// «Da solo» invia senza chiedere (decisione del capo del 07/12/2026): testo chiaro, voto e tetto obbligatori.
import { describe, expect, test } from "bun:test"

import {
  AUTO_SEND_NOT_READY,
  autoSendNotice,
} from "../../src/components/Settings/AutoSendNotice"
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
  test("il testo usa il nome che l'utente vede e dice cosa conta nel tetto", () => {
    const help = field("auto_apply")?.help ?? ""
    expect(help).toContain("«Serve intervento»") // lo stato che la Board mostra
    expect(help).not.toContain("in «Conferma»")
    const cap = field("auto_apply_daily_cap")
    expect(cap?.label).toContain("trattate")
    expect(cap?.help).toContain("anche quelle preparate e rimaste ferme")
  })
  test("voto minimo e tetto sono obbligatori, con valori di serie prudenti", () => {
    expect(field("auto_apply_min_vote")).toMatchObject({
      required: true,
      recommended: 8,
    })
    expect(field("auto_apply_daily_cap")).toMatchObject({
      required: true,
      recommended: 3,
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

// Spec dell'invio §6.3 (tappa I1a): finché manca un pezzo «Da solo» non prepara e non invia, e Impostazioni lo dice.
describe("Invio automatico non ancora disponibile", () => {
  test("acceso con un pezzo mancante: il messaggio c'è", () => {
    expect(autoSendNotice(true, false)).toBe(AUTO_SEND_NOT_READY)
    expect(AUTO_SEND_NOT_READY).toContain(
      "Invio automatico non ancora disponibile",
    )
  })
  test("spento, disponibile o stato non ancora letto: nessun messaggio", () => {
    expect(autoSendNotice(false, false)).toBe(null)
    expect(autoSendNotice(null, false)).toBe(null)
    expect(autoSendNotice(true, true)).toBe(null)
    expect(autoSendNotice(true, undefined)).toBe(null)
  })
  test("limiti di serie: 3 al giorno e minimo 75 (voto 8), anche per «Da solo»", () => {
    expect(field("daily_apply_cap")?.recommended).toBe(3)
    expect(field("min_apply_score")?.recommended).toBe(75)
    expect(field("auto_apply_daily_cap")?.recommended).toBe(3)
  })
})
