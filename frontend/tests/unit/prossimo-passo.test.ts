// R8: la colonna «Prossimo passo» dice che cosa fare adesso, in italiano e senza codici. Dati finti.
import { describe, expect, test } from "bun:test"

import { nextStep } from "../../src/components/Applications/nextStep"

const base = {
  status: "inviata",
  reason: null,
  interview_at: null,
  followup_draft: null,
  followup_sent_at: null,
  self_reported: false,
}
const NOW = new Date("2026-12-06T10:00:00Z")

describe("nextStep", () => {
  test("bozze e blocchi", () => {
    expect(nextStep({ ...base, status: "anteprima" }, NOW)).toContain(
      "conferma",
    )
    expect(nextStep({ ...base, status: "pronta" }, NOW)).toBe(
      "Conferma l'invio",
    )
    expect(
      nextStep(
        { ...base, status: "serve_intervento", reason: "Manca il CV" },
        NOW,
      ),
    ).toBe("Manca il CV")
  })
  test("un colloquio futuro viene prima di tutto", () => {
    const text = nextStep(
      { ...base, status: "colloquio", interview_at: "2026-12-08T15:30:00Z" },
      NOW,
    )
    expect(text).toBe("Colloquio il 08/12/2026, 16:30")
  })
  test("inviata: attesa o sollecito pronto", () => {
    expect(nextStep(base, NOW)).toBe("Aspetta una risposta")
    expect(nextStep({ ...base, followup_draft: "Buongiorno" }, NOW)).toContain(
      "Sollecito",
    )
    expect(
      nextStep(
        {
          ...base,
          followup_draft: "x",
          followup_sent_at: "2026-12-01T10:00:00Z",
        },
        NOW,
      ),
    ).toBe("Aspetta una risposta")
  })
  test("chiusa e senza stato noto", () => {
    expect(nextStep({ ...base, status: "rifiutata" }, NOW)).toContain("Chiusa")
    expect(nextStep({ ...base, status: "boh" }, NOW)).toBe("—")
  })
})
